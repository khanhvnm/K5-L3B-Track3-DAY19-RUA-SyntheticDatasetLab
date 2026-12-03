"""Tách log thành kept/rejected và in thống kê (xem INTERFACE.md mục 4).

Không sửa nội dung từng dòng, không bỏ mẫu trùng (chỉ đếm và báo số mẫu khác nhau).

    python filter.py --run data/runs/run_v2_20261203_163121.jsonl   # đếm lại đúng lần chạy trong README
    python filter.py                                               # mọi file của verifier_version mới nhất

Không truyền --run thì gộp MỌI file log có verifier_version mới nhất. Nếu vừa chạy thêm
generate.py, số liệu sẽ gồm cả lần chạy mới, nên khi tái lập số trong README hãy dùng --run.
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "data" / "runs"
KEPT = ROOT / "data" / "kept.jsonl"
REJECTED = ROOT / "data" / "rejected.jsonl"


def vkey(version: str):
    """'v10' > 'v2'."""
    m = re.search(r"\d+", version)
    return int(m.group()) if m else -1


def load(files):
    rows = []  # (dòng gốc, đối tượng, file)
    for fp in files:
        for line in fp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append((line, json.loads(line), fp.name))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", nargs="+", type=Path,
                    help="chỉ dùng các file log này (mặc định: mọi file của verifier_version mới nhất)")
    a = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if a.run:
        missing = [str(p) for p in a.run if not p.exists()]
        if missing:
            sys.exit(f"Không thấy file: {', '.join(missing)}")
        rows = load(a.run)
        used = rows
        versions = sorted({r["verifier_version"] for _, r, _ in rows}, key=vkey)
        print(f"file log: {', '.join(p.name for p in a.run)}  (verifier_version: {', '.join(versions)})")
    else:
        files = sorted(RUNS.glob("run_*.jsonl"))
        if not files:
            sys.exit("Chưa có file nào trong data/runs/. Chạy generate.py trước.")
        rows = load(files)
        latest = max((r["verifier_version"] for _, r, _ in rows), key=vkey)
        used = [x for x in rows if x[1]["verifier_version"] == latest]
        used_files = sorted({f for _, _, f in used})
        print(f"verifier_version mới nhất: {latest}  (bỏ {len(rows) - len(used)} lượt của bản cũ)")
        print(f"file log dùng: {', '.join(used_files)}")
        if len(used_files) > 1:
            print("  CHÚ Ý: đang gộp nhiều lần chạy. Dùng --run <file> để đếm riêng một lần chạy.")

    kept = [(l, r) for l, r, _ in used if r["passed"]]
    rejected = [(l, r) for l, r, _ in used if not r["passed"]]
    KEPT.write_text("".join(l + "\n" for l, _ in kept), encoding="utf-8")
    REJECTED.write_text("".join(l + "\n" for l, _ in rejected), encoding="utf-8")

    total = len(used)
    unique_kept = len({(r["task_id"], r["raw_output"]) for _, r in kept})
    print(f"\ntổng lượt: {total}   giữ: {len(kept)} ({unique_kept} mẫu khác nhau)   loại: {len(rejected)}")
    if total:
        print(f"pass rate: {len(kept) / total:.1%}")

    print("\nLoại theo lý do:")
    for reason, c in Counter(r["reason"].split(":")[0] for _, r in rejected).most_common():
        print(f"  {reason}: {c}")

    print("\nPass rate theo level:")
    by = {}
    for _, r, _ in used:
        s = by.setdefault(r["level"], [0, 0])
        s[0] += r["passed"]
        s[1] += 1
    for lv in sorted(by):
        p, n = by[lv]
        print(f"  level {lv}: {p}/{n} = {p / n:.1%}")

    per_task = defaultdict(lambda: [0, 0])  # task_id -> [PASS, FAIL]
    for _, r, _ in used:
        per_task[r["task_id"]][0 if r["passed"] else 1] += 1
    all_pass = sum(1 for p, f in per_task.values() if f == 0)
    all_fail = [t for t, (p, f) in sorted(per_task.items()) if p == 0]
    mixed = len(per_task) - all_pass - len(all_fail)
    pairs = sum(p * f for p, f in per_task.values())
    print(f"\nTheo task ({len(per_task)} task): toàn PASS {all_pass}, toàn FAIL {len(all_fail)}, lẫn lộn {mixed}")
    print(f"  task có ít nhất 1 PASS: {len(per_task) - len(all_fail)}")
    print(f"  cặp (PASS, FAIL) cùng task, dùng cho DPO: {pairs}")
    if all_fail:
        print(f"  task toàn FAIL: {', '.join(all_fail)}")

    print(f"\nghi {KEPT.name}, {REJECTED.name} trong data/")


if __name__ == "__main__":
    main()
