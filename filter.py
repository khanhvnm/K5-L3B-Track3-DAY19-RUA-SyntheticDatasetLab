"""Tách log thành kept/rejected và in thống kê (xem INTERFACE.md mục 4).

Chỉ lấy các lần chạy có verifier_version MỚI NHẤT. Không sửa nội dung từng dòng.

    python filter.py
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "data" / "runs"
KEPT = ROOT / "data" / "kept.jsonl"
REJECTED = ROOT / "data" / "rejected.jsonl"


def vkey(version: str):
    """'v10' > 'v2'."""
    m = re.search(r"\d+", version)
    return int(m.group()) if m else -1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    files = sorted(RUNS.glob("run_*.jsonl"))
    if not files:
        sys.exit("Chưa có file nào trong data/runs/. Chạy generate.py trước.")

    rows = []  # (dòng gốc, đối tượng)
    for fp in files:
        for line in fp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append((line, json.loads(line)))

    latest = max((r["verifier_version"] for _, r in rows), key=vkey)
    used = [(l, r) for l, r in rows if r["verifier_version"] == latest]

    kept = [l for l, r in used if r["passed"]]
    rejected = [(l, r) for l, r in used if not r["passed"]]
    KEPT.write_text("".join(l + "\n" for l in kept), encoding="utf-8")
    REJECTED.write_text("".join(l + "\n" for l, _ in rejected), encoding="utf-8")

    total = len(used)
    print(f"verifier_version mới nhất: {latest}  (bỏ {len(rows) - total} lượt của bản cũ)")
    print(f"tổng lượt: {total}   giữ: {len(kept)}   loại: {len(rejected)}")
    if total:
        print(f"pass rate: {len(kept) / total:.1%}")

    print("\nLoại theo lý do:")
    for reason, c in Counter(r["reason"].split(":")[0] for _, r in rejected).most_common():
        print(f"  {reason}: {c}")

    print("\nPass rate theo level:")
    by = {}
    for _, r in used:
        s = by.setdefault(r["level"], [0, 0])
        s[0] += r["passed"]
        s[1] += 1
    for lv in sorted(by):
        p, n = by[lv]
        print(f"  level {lv}: {p}/{n} = {p / n:.1%}")

    print(f"\nghi {KEPT.name}, {REJECTED.name} trong data/")


if __name__ == "__main__":
    main()
