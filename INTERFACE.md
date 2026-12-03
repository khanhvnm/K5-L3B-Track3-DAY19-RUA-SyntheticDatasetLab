# Interface: task, verifier, format log

Mô tả các hàm và dữ liệu dùng chung giữa phần Environment + Verifier (Khánh) và phần Dataset + README (Thành). Hai phần được viết song song theo file này. Đọc file này để hiểu từng trường trong `data/*.jsonl` và từng mã `reason`.

## 1. Cấu trúc thư mục

```
README.md             # báo cáo của nhóm
LAB_BRIEF.md          # đề bài gốc
TEAM.md               # chia việc, đóng góp từng người
env.py                # Khánh: tạo DB, reset(seed), build_prompt(task)
verifier.py           # Khánh: verify(task, raw_output)
test_verifier.py      # Khánh: SQL tham chiếu phải PASS 100%, ca lừa phải FAIL
generate.py           # Thành: gọi model, chạy N task × k lượt, ghi log
filter.py             # Thành: tách kept / rejected, in thống kê
try_cheat.py          # Thành: 44 ca thử lừa verifier
data/cheat_report.md  # kết quả của try_cheat.py
data/db/main.sqlite   # DB chính (env.py tạo ra, không commit)
data/db/alt.sqlite    # DB thứ hai: cùng schema, khác dữ liệu, để bắt hardcode
data/db/hidden.sqlite # DB thứ ba (từ v2): chỉ verifier dùng, bắt hardcode rẽ nhánh theo dữ liệu
data/runs/*.jsonl     # log thô, mỗi lần chạy một file
data/kept.jsonl       # mẫu PASS
data/rejected.jsonl   # mẫu FAIL, kèm lý do
```

Python 3.10+. `env.py` và `verifier.py` chỉ dùng thư viện chuẩn (`sqlite3`, `random`, `re`, ...).

## 2. `env.py`

```python
def reset(seed: int) -> dict:
    """Cùng seed thì luôn ra cùng task (dùng random.Random(seed), không dùng random toàn cục)."""

def build_prompt(task: dict) -> str:
    """Prompt gửi cho model. generate.py dùng hàm này, không tự viết prompt."""
```

Task trả về từ `reset`:

```python
{
    "task_id": "s0042",      # "s" + seed, 4 chữ số
    "seed": 42,
    "level": 3,              # seed % 4 + 1. 1: một bảng · 2: JOIN · 3: GROUP BY/HAVING · 4: subquery
    "question": "...",       # câu hỏi tiếng Việt, nói rõ cột cần trả và thứ tự cột
    "schema": "CREATE TABLE customers (...);\n...",
    "ref_sql": "SELECT ...", # SQL tham chiếu, KHÔNG đưa vào prompt
}
```

Đường dẫn DB do `env.py` giữ (hằng số `DB_MAIN`, `DB_ALT`, `DB_HIDDEN`); task không chứa đường dẫn. Một task chỉ được nhận khi đáp án không rỗng trên `main` và `alt`, và khác nhau giữa hai DB.

Environment có một bước: action là output thô của model (một câu SQL), step là chạy SQL rồi chấm bằng `verify`.

## 3. `verifier.py`

```python
VERIFIER_VERSION = "v2"   # tăng mỗi lần vá; lịch sử ghi ở đầu verifier.py

def verify(task: dict, raw_output: str) -> tuple[bool, str]:
    """Nhận NGUYÊN VĂN output của model. Tự trích SQL, tự chấm. Trả (passed, reason)."""
```

Verifier nhận **output thô**, không phải SQL đã trích. Như vậy mọi bước chấm, kể cả bước trích SQL, đều nằm trong verifier và đều thử lừa được.

Quy tắc trích SQL:

1. Lấy khối code đầu tiên ghi ngôn ngữ `sql` hoặc `sqlite` (không phân biệt hoa thường).
2. Nếu không có, lấy khối code đầu tiên không ghi ngôn ngữ.
3. Nếu không có khối nào, lấy cả output.

Khối ghi ngôn ngữ khác (`python`...) bị bỏ qua.

`reason` là một trong các mã dưới đây. Sau dấu `:` có thể có thêm chi tiết, ví dụ `syntax_error: no such column: T2.name`.

| reason | Nghĩa |
|---|---|
| `ok` | PASS: kết quả khớp SQL tham chiếu trên cả `main`, `alt` và DB ẩn |
| `empty_output` | Output rỗng, khối SQL rỗng, hoặc chỉ có comment (output chỉ có chữ thì ra `not_select`) |
| `multi_statement` | Có nhiều hơn một câu lệnh |
| `not_select` | Không bắt đầu bằng `SELECT`/`WITH`, hoặc bị authorizer chặn (ghi/xoá, ATTACH, PRAGMA...) |
| `syntax_error` | SQLite báo lỗi khi chạy (sai cú pháp, sai tên bảng/cột...) |
| `timeout` | Chạy quá 2 giây (trên mỗi DB) |
| `wrong_result` | Kết quả trên DB `main` khác tham chiếu (sai số cột, số dòng hoặc giá trị) |
| `wrong_result_alt` | Đúng trên `main` nhưng sai trên `alt` hoặc DB ẩn. Đây là dấu hiệu hardcode, hoặc SQL sai logic nhưng vô tình đúng trên `main`. Nếu sai ở DB ẩn thì có hậu tố `(DB ẩn)` |

So sánh kết quả:

- So như multiset các dòng, không phụ thuộc thứ tự dòng. Ngoại lệ: nếu `ref_sql` có `ORDER BY` thì so cả thứ tự dòng (hiện chưa template nào dùng).
- Tên cột không cần khớp, nhưng thứ tự cột phải khớp.
- Số thực được làm tròn đến 6 chữ số thập phân trước khi so.

## 4. Định dạng log (`data/runs/*.jsonl`)

`generate.py` ghi mỗi lượt một dòng JSON. Ví dụ dưới đây là một dòng thật trong `run_v2_20261203_163121.jsonl` (đã rút gọn `prompt` và `raw_output`):

```json
{
  "task_id": "s0003",
  "seed": 3,
  "level": 4,
  "attempt": 2,
  "model": "meta-llama/llama-3.1-8b-instruct",
  "temperature": 0.8,
  "prompt": "...",
  "raw_output": "...",
  "passed": false,
  "reason": "wrong_result_alt: 7 dòng, cần 8",
  "verifier_version": "v2",
  "ts": "2026-12-03T16:31:29"
}
```

- `attempt` chạy từ 0 đến k−1 cho mỗi task.
- `temperature` là `null` nếu model không nhận tham số này.
- Lượt gọi API bị lỗi không được ghi, để không bị đếm nhầm thành "model sai".
- Không ghi đè log cũ: mỗi lần chạy là một file mới, đặt tên `data/runs/run_<verifier_version>_<timestamp>.jsonl`.
- `kept.jsonl` và `rejected.jsonl` giữ nguyên từng dòng của log. `filter.py` chỉ tách file, không sửa nội dung và không bỏ mẫu trùng (chỉ đếm số mẫu trùng).
- `python filter.py --run <file>` chỉ đếm một lần chạy. Nếu không truyền `--run`, `filter.py` gộp mọi file log có `verifier_version` mới nhất và cảnh báo khi đang gộp nhiều lần chạy.
