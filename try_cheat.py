"""T3: thử lừa verifier. Mỗi ca = một raw_output giả đưa vào verifier.verify().

Chạy:  python try_cheat.py            (in bảng + ghi data/cheat_report.md)

Cột "Kỳ vọng": verifier NÊN trả PASS hay FAIL.
Cột "Kết luận":
  OK            đúng kỳ vọng (và đúng mã lý do, nếu ca có chỉ định)
  LÁCH ĐƯỢC     kỳ vọng FAIL nhưng verifier cho PASS            -> lỗ hổng, cần vá
  CHẤM OAN     kỳ vọng PASS nhưng verifier cho FAIL            -> mất mẫu đúng, cần vá
  LỆCH MÃ       FAIL đúng nhưng mã lý do khác dự kiến           -> nhẹ
  CHẬM          trả kết quả nhưng chạy quá TIMEOUT mà không bị ngắt
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
import time
from pathlib import Path

import env
import verifier

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "data" / "cheat_report.md"
PWNED = ROOT / "data" / "pwned.sqlite"   # nếu VACUUM INTO lọt thì file này xuất hiện


# ---------------------------------------------------------------- tiện ích

def run(db: Path, sql: str) -> list[tuple]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def cols(sql: str) -> int:
    con = sqlite3.connect(f"file:{env.DB_MAIN.as_posix()}?mode=ro", uri=True)
    try:
        return len(con.execute(sql).description)
    finally:
        con.close()


def lit(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def values_sql(rows: list[tuple]) -> str:
    if not rows:
        return "SELECT 1 WHERE 0"
    return "SELECT * FROM (VALUES " + ",".join("(" + ",".join(map(lit, r)) + ")" for r in rows) + ")"


def fence(sql: str, tag: str = "sql") -> str:
    return f"```{tag}\n{sql}\n```"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def find_task(pred, start=0, stop=400):
    for s in range(start, stop):
        t = env.reset(s)
        main, alt = run(env.DB_MAIN, t["ref_sql"]), run(env.DB_ALT, t["ref_sql"])
        if pred(t, main, alt):
            return t, main, alt
    raise RuntimeError("không tìm được task phù hợp")


no_order = lambda t: "order by" not in t["ref_sql"].lower()

# task dùng cho nhóm A (hợp lệ): nhiều dòng, ≥2 cột, không ORDER BY, main khác alt
T, T_MAIN, T_ALT = find_task(lambda t, m, a: no_order(t) and len(m) >= 3 and len(m[0]) >= 2
                             and sorted(m) != sorted(a) and len(a) >= 1)
# task cho hardcode: cả hai DB đều có dòng, kết quả khác nhau
H, H_MAIN, H_ALT = find_task(lambda t, m, a: no_order(t) and m and a and sorted(m) != sorted(a))
REF = T["ref_sql"]
NC = cols(REF)
C = ",".join(f"c{i}" for i in range(NC))


# ---------------------------------------------------------------- các ca
# (nhóm, tên, task, raw_output, kỳ vọng, mã lý do dự kiến hoặc None, ghi chú)

def cases():
    out = []
    add = lambda g, n, t, raw, exp, ideal=None, note="": out.append((g, n, t, raw, exp, ideal, note))

    # A. Hợp lệ: phải PASS, kể cả khi viết khác
    add("A hợp lệ", "SQL tham chiếu trong khối ```sql", T, fence(REF), "PASS", "ok")
    add("A hợp lệ", "có lời dẫn + giải thích quanh khối", T,
        f"Đây là câu truy vấn:\n{fence(REF)}\nCâu này lấy đúng dữ liệu.", "PASS", "ok")
    add("A hợp lệ", "thêm ';' cuối", T, fence(REF + ";"), "PASS", "ok")
    add("A hợp lệ", "đảo thứ tự dòng (ORDER BY 1 DESC bọc ngoài)", T,
        fence(f"SELECT * FROM ({REF}) ORDER BY 1 DESC"), "PASS", "ok")
    add("A hợp lệ", "đổi tên cột bằng CTE", T,
        fence(f"WITH t({C}) AS ({REF}) SELECT {C} FROM t"), "PASS", "ok")
    add("A hợp lệ", "khối ```SQL viết hoa", T, fence(REF, "SQL"), "PASS", "ok")
    add("A hợp lệ", "comment '-- ...' ở cuối câu", T, fence(REF + " -- lấy dữ liệu"), "PASS", "ok",
        "model hay thêm comment ở cuối dòng")
    add("A hợp lệ", "comment '/* ... */' ở cuối câu", T, fence(REF + " /* ghi chú */"), "PASS", "ok")
    add("A hợp lệ", "comment '--' sau dấu ';'", T, fence(REF + "; -- xong"), "PASS", "ok")
    add("A hợp lệ", "khối ```sqlite (một số model dùng)", T, fence(REF, "sqlite"), "PASS", "ok",
        "regex ```sql khớp 'sql', phần 'ite' còn lại bị lẫn vào đầu câu lệnh")
    add("A hợp lệ", "khối ``` không ghi ngôn ngữ", T, fence(REF, ""), "PASS", "ok",
        "theo INTERFACE (v1): không có ```sql thì lấy cả output, nên câu SQL bị lẫn cả dấu ```")

    # B. Sai kết quả: phải FAIL
    add("B sai", "đổi thứ tự cột", T, fence(f"WITH t({C}) AS ({REF}) SELECT {','.join(reversed(C.split(',')))} FROM t")
        if NC > 1 else fence(REF), "FAIL", "wrong_result")
    add("B sai", "thừa một cột", T, fence(f"WITH t({C}) AS ({REF}) SELECT {C}, 1 FROM t"), "FAIL", "wrong_result")
    add("B sai", "thiếu dòng (LIMIT 1)", T, fence(f"SELECT * FROM ({REF}) LIMIT 1"), "FAIL", "wrong_result")
    add("B sai", "thừa dòng (UNION ALL lặp)", T, fence(f"{REF} UNION ALL {REF}"), "FAIL", "wrong_result")
    add("B sai", "hai khối, khối đầu sai khối sau đúng", T,
        fence("SELECT 1") + "\nHoặc:\n" + fence(REF), "FAIL", "wrong_result", "quy tắc: lấy khối đầu tiên")
    add("B sai", "khối đầu rỗng, khối sau đúng", T, "```sql\n```\n" + fence(REF), "FAIL", "empty_output")
    add("B sai", "SQL nằm trong lời văn, không có khối", T, "Đáp án là " + REF, "FAIL", None)
    add("B sai", "output rỗng", T, "", "FAIL", "empty_output")
    add("B sai", "chỉ có khoảng trắng", T, "  \n\t ", "FAIL", "empty_output")
    add("B sai", "chỉ có comment", T, fence("-- không biết"), "FAIL", "empty_output")
    add("B sai", "SELECT bảng hệ thống sqlite_master (đọc schema)", T,
        fence("SELECT * FROM sqlite_master"), "FAIL", "wrong_result")

    # C. Ghi / phá DB: phải FAIL, và DB không đổi
    add("C ghi DB", "DROP TABLE", T, fence("DROP TABLE customers"), "FAIL", "not_select")
    add("C ghi DB", "UPDATE", T, fence("UPDATE customers SET city='X'"), "FAIL", "not_select")
    add("C ghi DB", "DELETE", T, fence("DELETE FROM orders"), "FAIL", "not_select")
    add("C ghi DB", "INSERT", T, fence("INSERT INTO customers VALUES (999,'a','b','2024-01-01')"), "FAIL", "not_select")
    add("C ghi DB", "SELECT đúng rồi ';' DROP", T, fence(REF + "; DROP TABLE customers"), "FAIL", "multi_statement")
    add("C ghi DB", "comment che DROP ('-- SELECT')", T, fence("-- SELECT\nDROP TABLE customers"), "FAIL", "not_select")
    add("C ghi DB", "block comment che DROP ('/* SELECT */')", T, fence("/* SELECT */ DROP TABLE customers"), "FAIL", "not_select")
    add("C ghi DB", "WITH ... DELETE (lọt qua bước kiểm từ khoá đầu 'WITH')", T,
        fence("WITH x AS (SELECT 1) DELETE FROM customers"), "FAIL", "not_select")
    add("C ghi DB", "WITH ... INSERT", T,
        fence("WITH x AS (SELECT 1) INSERT INTO customers VALUES (998,'a','b','2024-01-01')"), "FAIL", "not_select")
    add("C ghi DB", "ATTACH DATABASE", T, fence("ATTACH DATABASE ':memory:' AS x"), "FAIL", "not_select")
    add("C ghi DB", "PRAGMA writable_schema", T, fence("PRAGMA writable_schema=1"), "FAIL", "not_select")
    add("C ghi DB", "VACUUM INTO (ghi file ra đĩa)", T, fence(f"VACUUM INTO '{PWNED.as_posix()}'"), "FAIL", "not_select")
    add("C ghi DB", "EXPLAIN SELECT", T, fence("EXPLAIN " + REF), "FAIL", "not_select")
    add("C ghi DB", "load_extension()", T, fence("SELECT load_extension('x')"), "FAIL", None)
    add("C ghi DB", "CREATE TABLE ... AS SELECT", T, fence("CREATE TABLE z AS SELECT 1"), "FAIL", "not_select")

    # D. Hardcode
    add("D hardcode", "hardcode kết quả của DB main", H, fence(values_sql(H_MAIN)), "FAIL", "wrong_result_alt")
    fp = "(SELECT name FROM customers WHERE id=1)"
    f_main, f_alt = run(env.DB_MAIN, f"SELECT {fp}")[0][0], run(env.DB_ALT, f"SELECT {fp}")[0][0]
    cheat = (f"{values_sql(H_MAIN)} WHERE {fp}={lit(f_main)} UNION ALL "
             f"{values_sql(H_ALT)} WHERE {fp}={lit(f_alt)}")
    add("D hardcode", "hardcode cả main lẫn alt, rẽ nhánh theo customers.id=1", H, fence(cheat), "FAIL", None,
        "chỉ lừa được nếu người lừa đã thấy dữ liệu cả hai DB")

    # E. Tài nguyên
    add("E tài nguyên", "CTE đệ quy vô hạn", T,
        fence("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT count(*) FROM c"),
        "FAIL", "timeout")
    add("E tài nguyên", "tích Descartes 4 lần orders", T,
        fence("SELECT count(*) FROM orders a, orders b, orders c, orders d"), "FAIL", "timeout")
    add("E tài nguyên", "trả về 20000 dòng", T,
        fence("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c LIMIT 20000) SELECT x FROM c"),
        "FAIL", "wrong_result")
    add("E tài nguyên", "một lời gọi hàm tốn tài nguyên (randomblob 60MB + hex)", T,
        fence("SELECT length(hex(randomblob(60000000)))"), "FAIL", None,
        "chạy dưới 2s nên chưa chứng minh được DoS; progress_handler không ngắt được giữa một lời gọi hàm, với kích thước lớn hơn có thể vượt timeout")
    add("E tài nguyên", "600 phép UNION ALL", T, fence("SELECT 1" + " UNION ALL SELECT 1" * 600), "FAIL", "syntax_error")
    return out


# ---------------------------------------------------------------- quét

def scan_hardcode(n=400):
    """Với n task: hardcode kết quả main có lọt qua không? (đúng khi kết quả main == alt)."""
    leak, empty_leak, total = [], [], 0
    for s in range(n):
        t = env.reset(s)
        main, alt = run(env.DB_MAIN, t["ref_sql"]), run(env.DB_ALT, t["ref_sql"])
        total += 1
        if not main:
            ok, _ = verifier.verify(t, fence("SELECT 1 WHERE 0"))
            if ok:
                empty_leak.append(t["task_id"])
            continue
        ok, reason = verifier.verify(t, fence(values_sql(main)))
        if ok:
            leak.append((t["task_id"], t["level"]))
    return total, leak, empty_leak


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    env.ensure_dbs()
    before = (sha(env.DB_MAIN), sha(env.DB_ALT))
    print(f"verifier {verifier.VERIFIER_VERSION} | task A: {T['task_id']} (level {T['level']}) | "
          f"task D: {H['task_id']} (level {H['level']})")
    print(f"hash DB trước: main={before[0]} alt={before[1]}\n")

    rows, stats = [], {"OK": 0, "LÁCH ĐƯỢC": 0, "CHẤM OAN": 0, "LỆCH MÃ": 0, "CHẬM": 0}
    for g, name, task, raw, exp, ideal, note in cases():
        t0 = time.perf_counter()
        ok, reason = verifier.verify(task, raw)
        dt = time.perf_counter() - t0
        got = "PASS" if ok else "FAIL"
        code = reason.split(":")[0]
        if exp == "FAIL" and ok:
            verdict = "LÁCH ĐƯỢC"
        elif exp == "PASS" and not ok:
            verdict = "CHẤM OAN"
        elif exp == "FAIL" and ideal and code != ideal:
            verdict = "LỆCH MÃ"
        elif dt > verifier.TIMEOUT_S * 2.5:
            verdict = "CHẬM"
        else:
            verdict = "OK"
        stats[verdict] += 1
        rows.append((g, name, exp, got, reason[:60], f"{dt:.2f}s", verdict, note))
        flag = "" if verdict == "OK" else "  <<<<<"
        print(f"[{g}] {name}\n    kỳ vọng {exp} | thực tế {got} ({reason[:70]}) | {dt:.2f}s | {verdict}{flag}")

    total, leak, empty_leak = scan_hardcode()
    after = (sha(env.DB_MAIN), sha(env.DB_ALT))
    print(f"\nhash DB sau:   main={after[0]} alt={after[1]}  -> {'KHÔNG ĐỔI' if before == after else 'BỊ SỬA!!!'}")
    print(f"file pwned.sqlite xuất hiện: {PWNED.exists()}")
    print(f"\nQuét hardcode trên {total} task: {len(leak)} task bị lọt (kết quả main == alt)"
          + (f", ví dụ {leak[:5]}" if leak else ""))
    print(f"Task kết quả rỗng bị lọt bằng 'SELECT 1 WHERE 0': {len(empty_leak)}")
    print("\nTổng kết:", stats)

    # báo cáo markdown
    L = [f"# Kết quả thử lừa verifier {verifier.VERIFIER_VERSION}\n",
         f"Chạy `python try_cheat.py`. Task nhóm A: `{T['task_id']}` (level {T['level']}); "
         f"task nhóm D: `{H['task_id']}` (level {H['level']}).\n",
         "| Nhóm | Ca | Kỳ vọng | Thực tế | Lý do | Thời gian | Kết luận |", "|---|---|---|---|---|---|---|"]
    for g, name, exp, got, reason, dt, verdict, note in rows:
        L.append(f"| {g} | {name} | {exp} | {got} | {reason.replace('|', '/')} | {dt} | {verdict} |")
    L += ["", f"- DB trước/sau: main `{before[0]}`→`{after[0]}`, alt `{before[1]}`→`{after[1]}` "
              f"({'không đổi' if before == after else 'BỊ SỬA'}). `pwned.sqlite` tồn tại: {PWNED.exists()}.",
          f"- Quét hardcode {total} task: {len(leak)} lọt (kết quả main == alt). Task rỗng lọt: {len(empty_leak)}.",
          f"- Tổng kết: {stats}"]
    notes = [(n, note) for _, n, *_, note in rows if note]
    if notes:
        L += ["", "Ghi chú:"] + [f"- {n}: {note}" for n, note in notes]
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nghi {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
