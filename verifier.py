"""Verifier cho task Text-to-SQL (xem INTERFACE.md, mục 3).

verify(task, raw_output) -> (passed, reason)

Các bước:
  1. Trích SQL từ output thô: khối code đầu tiên ghi `sql`/`sqlite`; nếu không có thì khối
     code đầu tiên không ghi ngôn ngữ; nếu không có khối nào thì lấy cả output.
  2. Chặn: output rỗng (hoặc chỉ có comment), nhiều câu lệnh, không phải SELECT/WITH.
  3. Chạy trên DB main (read-only + authorizer chỉ cho đọc + timeout), so với SQL tham chiếu.
  4. Chạy lại trên DB alt và DB ẩn (khác dữ liệu) để bắt đáp án hardcode.

Lịch sử:
  v1  bản đầu.
  v2  vá theo data/cheat_report.md (T3):
      - comment `-- ...` ở cuối câu bị chấm oan `syntax_error`         -> sửa bước kiểm tra câu lệnh hoàn chỉnh
      - khối ```sqlite và khối ``` không ghi ngôn ngữ bị chấm oan      -> sửa cách trích SQL
      - output chỉ có comment ra `syntax_error`                         -> ra `empty_output`
      - hardcode cả main lẫn alt (rẽ nhánh theo customers.id=1) lách được  -> thêm DB ẩn thứ ba
"""

from __future__ import annotations

import re
import sqlite3
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path

from env import DB_ALT, DB_HIDDEN, DB_MAIN, ensure_dbs

VERIFIER_VERSION = "v2"
TIMEOUT_S = 2.0
MAX_ROWS = 10_000          # kết quả lớn hơn mức này coi như sai, tránh tràn bộ nhớ
FLOAT_DIGITS = 6           # làm tròn số thực trước khi so

# Khối code: ```<lang>\n ... ```. lang có thể rỗng. Chỉ nhận lang sql/sqlite hoặc rỗng.
_CODE_BLOCK = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[ \t]*\n?(.*?)```", re.DOTALL)
_SQL_LANGS = {"sql", "sqlite"}
_LEADING_COMMENTS = re.compile(r"^\s*(?:--[^\n]*(?:\n|$)|/\*.*?\*/|\s)*", re.DOTALL)
_ORDER_BY = re.compile(r"\border\s+by\b", re.IGNORECASE)

# Authorizer: chỉ cho phép đọc. Mọi thao tác khác (INSERT, UPDATE, DROP, ATTACH, PRAGMA...) bị từ chối.
_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
if hasattr(sqlite3, "SQLITE_RECURSIVE"):
    _ALLOWED_ACTIONS.add(sqlite3.SQLITE_RECURSIVE)


class _Timeout(Exception):
    pass


class _TooManyRows(Exception):
    pass


def extract_sql(raw_output: str) -> str:
    text = raw_output or ""
    blocks = [(lang.lower(), body) for lang, body in _CODE_BLOCK.findall(text)]
    sql = next((b for lang, b in blocks if lang in _SQL_LANGS), None)
    if sql is None:
        sql = next((b for lang, b in blocks if lang == ""), None)
    if sql is None:
        sql = text
    return sql.strip().rstrip(";").strip()


def _authorizer(action, *_args):
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def _execute(db: Path, sql: str) -> list[tuple]:
    """Chạy SQL ở chế độ read-only, chỉ cho đọc, có timeout. Raise exception nếu có lỗi."""
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    deadline = time.monotonic() + TIMEOUT_S
    con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1000)
    con.set_authorizer(_authorizer)
    try:
        cur = con.execute(sql)
        rows = cur.fetchmany(MAX_ROWS + 1)
        if len(rows) > MAX_ROWS:
            raise _TooManyRows
        return rows
    except sqlite3.OperationalError as e:
        if "interrupted" in str(e).lower():
            raise _Timeout from e
        raise
    finally:
        con.close()


@lru_cache(maxsize=None)
def _reference(db: Path, ref_sql: str) -> tuple[tuple, ...]:
    return tuple(_execute(db, ref_sql))


def _normalize(rows) -> list[tuple]:
    return [tuple(round(v, FLOAT_DIGITS) if isinstance(v, float) else v for v in row) for row in rows]


def _same_result(got, ref, ordered: bool) -> tuple[bool, str]:
    got, ref = _normalize(got), _normalize(ref)
    got_cols = len(got[0]) if got else None
    ref_cols = len(ref[0]) if ref else None
    if got and ref and got_cols != ref_cols:
        return False, f"{got_cols} cột, cần {ref_cols}"
    if len(got) != len(ref):
        return False, f"{len(got)} dòng, cần {len(ref)}"
    same = got == ref if ordered else Counter(got) == Counter(ref)
    return same, "" if same else "giá trị khác"


def verify(task: dict, raw_output: str) -> tuple[bool, str]:
    ensure_dbs()
    sql = extract_sql(raw_output)
    body = _LEADING_COMMENTS.sub("", sql)
    if not body:  # rỗng, hoặc chỉ có comment
        return False, "empty_output"

    # "\n;" thay vì ";": nếu câu kết thúc bằng comment `-- ...` thì ";" không bị tính là một phần của comment.
    if not sqlite3.complete_statement(sql + "\n;"):
        return False, "syntax_error: câu lệnh chưa hoàn chỉnh"

    first_word = (re.match(r"\w+", body) or [""])[0].upper()
    if first_word not in ("SELECT", "WITH"):
        return False, f"not_select: bắt đầu bằng '{first_word or body[:20]}'"

    ordered = bool(_ORDER_BY.search(task["ref_sql"]))
    checks = (
        (DB_MAIN, "wrong_result", ""),
        (DB_ALT, "wrong_result_alt", ""),
        (DB_HIDDEN, "wrong_result_alt", " (DB ẩn)"),
    )
    for db, fail_reason, where in checks:
        try:
            got = _execute(db, sql)
        except _Timeout:
            return False, f"timeout: quá {TIMEOUT_S:g}s"
        except _TooManyRows:
            return False, f"{fail_reason}: hơn {MAX_ROWS} dòng{where}"
        except sqlite3.ProgrammingError as e:
            if "one statement" in str(e).lower():
                return False, "multi_statement"
            return False, f"syntax_error: {e}"
        except sqlite3.DatabaseError as e:
            msg = str(e)
            if "not authorized" in msg.lower():
                return False, f"not_select: {msg}"
            return False, f"syntax_error: {msg}"
        except Exception as e:  # noqa: BLE001  (lỗi lạ vẫn phải trả FAIL có lý do, không được crash)
            return False, f"syntax_error: {type(e).__name__}: {e}"

        ok, detail = _same_result(got, _reference(db, task["ref_sql"]), ordered)
        if not ok:
            return False, f"{fail_reason}: {detail}{where}"

    return True, "ok"


if __name__ == "__main__":
    import sys

    from env import reset

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    fails = []
    for s in range(n):
        t = reset(s)
        ok, reason = verify(t, f"```sql\n{t['ref_sql']}\n```")
        if not ok:
            fails.append((t["task_id"], reason))
    print(f"SQL tham chiếu PASS {n - len(fails)}/{n}")
    for f in fails:
        print("  FAIL", f)
