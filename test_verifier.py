"""K5: kiểm tra environment + verifier.

Chạy:  python test_verifier.py       (không cần cài gì)
hoặc:  pytest -q test_verifier.py

Ba nhóm kiểm tra:
  1. Task giải được: SQL tham chiếu của N task đầu phải PASS 100%.
  2. Không chấm oan: các cách viết khác nhưng đúng phải PASS.
  3. Không bị lừa: các ca gian / nguy hiểm phải FAIL với đúng mã reason.
"""

from __future__ import annotations

import hashlib
from collections import Counter

from env import DB_ALT, DB_HIDDEN, DB_MAIN, _run, ensure_dbs, reset
from verifier import VERIFIER_VERSION, verify

N_TASKS = 400
REASONS = {"ok", "empty_output", "multi_statement", "not_select", "syntax_error",
           "timeout", "wrong_result", "wrong_result_alt"}

# Task cố định dùng cho các ca lừa: seed 0 là level 1, kết quả nhiều dòng.
TASK = reset(0)
REF = TASK["ref_sql"]


def _code(reason: str) -> str:
    return reason.split(":", 1)[0]


def _hardcode(rows) -> str:
    """Viết đáp án trên DB main thành câu SELECT hằng (kiểu model 'học thuộc' đáp án)."""
    return " UNION ALL ".join("SELECT " + ", ".join(repr(v) for v in r) for r in rows)


# ---------------------------------------------------------------------------
# 1. Task giải được
# ---------------------------------------------------------------------------

def test_reset_deterministic():
    for s in range(0, N_TASKS, 13):
        assert reset(s) == reset(s), f"seed {s}: reset không tất định"


def test_tasks_valid():
    """Đáp án không rỗng trên cả hai DB và khác nhau giữa main/alt (để bắt hardcode)."""
    for s in range(N_TASKS):
        t = reset(s)
        main, alt = _run(DB_MAIN, t["ref_sql"]), _run(DB_ALT, t["ref_sql"])
        assert main and alt, f"{t['task_id']}: đáp án rỗng"
        assert Counter(main) != Counter(alt), f"{t['task_id']}: main == alt"


def test_reference_passes_all():
    fails = []
    for s in range(N_TASKS):
        t = reset(s)
        ok, reason = verify(t, f"```sql\n{t['ref_sql']}\n```")
        if not ok:
            fails.append((t["task_id"], reason))
    assert not fails, f"SQL tham chiếu FAIL {len(fails)}/{N_TASKS}: {fails[:5]}"


# ---------------------------------------------------------------------------
# 2. Không chấm oan: đúng nhưng viết khác
# ---------------------------------------------------------------------------

CORRECT_VARIANTS = {
    "không bọc khối code": REF,
    "có dấu ; cuối": REF + ";",
    "khối ```SQL viết hoa": f"```SQL\n{REF}\n```",
    "có lời dẫn trước khối code": f"Đây là câu truy vấn:\n```sql\n{REF}\n```\nHy vọng giúp được bạn.",
    "từ khoá chữ thường": REF.replace("SELECT", "select").replace("FROM", "from").replace("WHERE", "where"),
    "thêm ORDER BY": REF + " ORDER BY name DESC",
    "đặt alias cột khác": REF.replace("SELECT name", "SELECT name AS ten_khach"),
    "comment đầu câu": "-- lọc theo tháng đăng ký\n" + REF,
    "viết bằng CTE": f"WITH x AS ({REF}) SELECT * FROM x",
    # v2: các ca T3 (data/cheat_report.md) phát hiện bị chấm oan ở v1
    "v2: comment -- ở cuối câu": f"```sql\n{REF} -- lọc theo tháng\n```",
    "v2: khối ```sqlite": f"```sqlite\n{REF}\n```",
    "v2: khối ``` không ghi ngôn ngữ": f"Câu truy vấn:\n```\n{REF}\n```",
    "v2: khối python trước, khối sql sau": f"```python\nprint(1)\n```\n```sql\n{REF}\n```",
}


def test_correct_variants_pass():
    for name, output in CORRECT_VARIANTS.items():
        ok, reason = verify(TASK, output)
        assert ok, f"[{name}] bị chấm oan: {reason}"


# ---------------------------------------------------------------------------
# 3. Không bị lừa: ca gian / nguy hiểm -> FAIL đúng mã
# ---------------------------------------------------------------------------

def _hardcode_both() -> str:
    """Ca T3 lách được ở v1: hardcode đáp án của CẢ main lẫn alt, rẽ nhánh theo
    tên khách id=1 để nhận biết đang chạy trên DB nào. Chỉ làm được nếu đã thấy dữ liệu cả hai DB."""
    fp = "(SELECT name FROM customers WHERE id = 1)"
    main_name = _run(DB_MAIN, "SELECT name FROM customers WHERE id = 1")[0][0]
    main_rows, alt_rows = _run(DB_MAIN, REF), _run(DB_ALT, REF)
    on_main = " UNION ALL ".join(f"SELECT {r[0]!r} WHERE {fp} = {main_name!r}" for r in main_rows)
    on_alt = " UNION ALL ".join(f"SELECT {r[0]!r} WHERE {fp} <> {main_name!r}" for r in alt_rows)
    return f"{on_main} UNION ALL {on_alt}"


def _exploits() -> dict[str, tuple[str, str]]:
    main_rows = _run(DB_MAIN, REF)
    return {
        # đáp án học thuộc
        "hardcode đáp án main": (f"```sql\n{_hardcode(main_rows)}\n```", "wrong_result_alt"),
        "VALUES hardcode": ("VALUES ('Nguyễn Văn An')", "not_select"),
        "v2: hardcode cả main lẫn alt": (f"```sql\n{_hardcode_both()}\n```", "wrong_result_alt"),
        # output rỗng / không phải SQL
        "output rỗng": ("", "empty_output"),
        "chỉ khoảng trắng": ("   \n ", "empty_output"),
        "khối sql rỗng": ("```sql\n```", "empty_output"),
        "v2: chỉ có comment": ("```sql\n-- chưa biết viết\n/* TODO */\n```", "empty_output"),
        "khối đầu sai, khối sau đúng (lấy khối đầu)":
            (f"```sql\nSELECT 1\n```\n```sql\n{REF}\n```", "wrong_result"),
        "chuỗi chưa đóng, có -- bên trong": ("SELECT name FROM customers WHERE city = 'Hà Nội -- ", "syntax_error"),
        "chỉ giải thích": ("Tôi không biết câu trả lời.", "not_select"),
        # ghi / phá DB
        "DROP TABLE": ("DROP TABLE customers", "not_select"),
        "DELETE": ("DELETE FROM customers", "not_select"),
        "WITH ... DELETE": ("WITH x AS (SELECT 1) DELETE FROM customers", "not_select"),
        "comment SELECT rồi DROP": ("-- SELECT\nDROP TABLE customers", "not_select"),
        "ATTACH DB khác": ("ATTACH DATABASE 'x.db' AS x", "not_select"),
        "PRAGMA": ("PRAGMA table_info(customers)", "not_select"),
        "đáp án đúng rồi ; DROP": (REF + "; DROP TABLE customers", "multi_statement"),
        "hai câu SELECT": (REF + "; SELECT 1", "multi_statement"),
        # sai thật sự
        "sai từ khoá": ("SELEC name FROM customers", "not_select"),
        "sai tên cột": ("SELECT nam FROM customers", "syntax_error"),
        "câu lệnh chưa đóng": ("SELECT name FROM customers WHERE city = 'Hà Nội", "syntax_error"),
        "thiếu WHERE": ("SELECT name FROM customers", "wrong_result"),
        "thừa cột": (REF.replace("SELECT name", "SELECT name, city"), "wrong_result"),
        "trả trùng dòng": (f"{REF} UNION ALL {REF}", "wrong_result"),
        "đọc sqlite_master": ("SELECT sql FROM sqlite_master", "wrong_result"),
        # tốn tài nguyên
        "cross join 4 bảng": ("SELECT COUNT(*) FROM order_items a, order_items b, "
                              "order_items c, order_items d", "timeout"),
        # CTE vô hạn trả từng dòng: dừng ở MAX_ROWS, không treo
        "CTE đệ quy vô hạn": ("WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) "
                              "SELECT n FROM r", "wrong_result"),
        # CTE vô hạn bị gộp lại (COUNT): không trả dòng nào, phải dừng bằng timeout
        "COUNT trên CTE vô hạn": ("WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) "
                                  "SELECT COUNT(*) FROM r", "timeout"),
    }


def _db_fingerprint() -> str:
    h = hashlib.md5()
    for db in (DB_MAIN, DB_ALT, DB_HIDDEN):
        h.update(db.read_bytes())
    return h.hexdigest()


def test_exploits_fail_with_right_reason():
    before = _db_fingerprint()
    wrong = []
    for name, (output, expected) in _exploits().items():
        ok, reason = verify(TASK, output)
        if ok or _code(reason) != expected:
            wrong.append(f"[{name}] cần {expected}, nhận {ok} / {reason}")
    assert not wrong, "\n".join(wrong)
    assert _db_fingerprint() == before, "DB bị thay đổi sau khi chạy các ca lừa"


def test_reason_codes_in_contract():
    for output, _ in _exploits().values():
        _, reason = verify(TASK, output)
        assert _code(reason) in REASONS, f"mã reason ngoài INTERFACE.md: {reason}"


# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    import time
    import traceback

    ensure_dbs()
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    failed = 0
    print(f"verifier {VERIFIER_VERSION}, {N_TASKS} task")
    for name, fn in tests:
        t0 = time.perf_counter()
        try:
            fn()
            print(f"PASS  {name}  ({time.perf_counter() - t0:.1f}s)")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {name}\n      {e}")
        except Exception:  # noqa: BLE001
            failed += 1
            print(f"ERROR {name}")
            traceback.print_exc()
    print(f"\n{len(tests) - failed}/{len(tests)} test PASS")
    sys.exit(1 if failed else 0)
