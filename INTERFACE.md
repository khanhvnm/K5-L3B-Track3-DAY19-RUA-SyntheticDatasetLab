# Interface chung (bước 0)

Hợp đồng giữa phần Environment + Verifier (Khánh) và phần Dataset + README (Thành).
Hai bên code theo file này để làm song song. Muốn đổi gì ở đây thì báo người kia trước khi push.

## 1. Cấu trúc thư mục

```
env.py              # Khánh: reset(seed), build_prompt(task)
verifier.py         # Khánh: verify(task, raw_output)
test_verifier.py    # Khánh: SQL tham chiếu phải PASS 100%, các ca lừa phải FAIL
generate.py         # Thành: gọi model, chạy N task × k lượt, ghi log
filter.py           # Thành: tách kept / rejected, in thống kê
data/db/main.sqlite # DB chính (env.py tạo ra)
data/db/alt.sqlite  # DB thứ hai: cùng schema, khác dữ liệu (để bắt hardcode)
data/db/hidden.sqlite # DB thứ ba (từ v2): chỉ verifier dùng, bắt hardcode dò theo dữ liệu
data/runs/*.jsonl   # log thô của mỗi lần chạy
data/kept.jsonl     # mẫu PASS
data/rejected.jsonl # mẫu FAIL, kèm lý do
README.md
```

Python 3.10+. `env.py` và `verifier.py` chỉ dùng thư viện chuẩn (`sqlite3`, `random`, `re`, ...).

## 2. `env.py`

```python
def reset(seed: int) -> dict:
    """Cùng seed thì luôn ra cùng task (dùng random.Random(seed), không dùng random toàn cục)."""

def build_prompt(task: dict) -> str:
    """Prompt gửi cho model. Cả hai bên dùng chung hàm này, generate.py không tự viết prompt."""
```

Task trả về từ `reset`:

```python
{
    "task_id": "s0042",      # "s" + seed, 4 chữ số
    "seed": 42,
    "level": 2,              # 1: một bảng · 2: JOIN · 3: GROUP BY/HAVING · 4: subquery
    "question": "Những khách hàng nào ở Hà Nội đã mua sản phẩm loại 'Sách'?",
    "schema": "CREATE TABLE customers (...);\nCREATE TABLE orders (...);",
    "ref_sql": "SELECT ...", # SQL tham chiếu, KHÔNG đưa vào prompt
}
```

Đường dẫn DB do `env.py` giữ (hằng số `DB_MAIN`, `DB_ALT`). Task không chứa đường dẫn.

## 3. `verifier.py`

```python
VERIFIER_VERSION = "v2"   # tăng mỗi lần vá (v3, v4, ...); lịch sử ghi ở đầu verifier.py

def verify(task: dict, raw_output: str) -> tuple[bool, str]:
    """Nhận NGUYÊN VĂN output của model. Tự trích SQL, tự chấm. Trả (passed, reason)."""
```

Verifier nhận **output thô**, không phải SQL đã trích. Như vậy mọi bước chấm (kể cả trích SQL) nằm trong verifier và đều thử lừa được.

Quy tắc trích SQL (v2): lấy khối code đầu tiên ghi ngôn ngữ `sql` hoặc `sqlite` (không phân biệt hoa thường). Nếu không có, lấy khối code đầu tiên không ghi ngôn ngữ. Nếu không có khối nào, lấy cả output. Khối ghi ngôn ngữ khác (`python`...) bị bỏ qua.

`reason` là một trong các mã sau. Có thể thêm chi tiết sau dấu `:`, ví dụ `syntax_error: near "FORM"`.

| reason | Nghĩa |
|---|---|
| `ok` | PASS: kết quả khớp SQL tham chiếu trên cả `main`, `alt` và DB ẩn |
| `empty_output` | Output rỗng, khối SQL rỗng, hoặc chỉ có comment (output chỉ có chữ thì ra `not_select`) |
| `multi_statement` | Có nhiều hơn một câu lệnh |
| `not_select` | Không bắt đầu bằng `SELECT`/`WITH`, hoặc bị authorizer chặn (ghi/xoá, ATTACH, PRAGMA...) |
| `syntax_error` | SQLite báo lỗi khi chạy |
| `timeout` | Chạy quá 2 giây (trên mỗi DB) |
| `wrong_result` | Kết quả trên DB `main` khác tham chiếu |
| `wrong_result_alt` | Đúng trên `main` nhưng sai trên `alt` hoặc DB ẩn (hardcode, hoặc SQL sai logic nhưng vô tình đúng trên `main`; DB ẩn có hậu tố `(DB ẩn)`) |

So sánh kết quả: so multiset các dòng, không phụ thuộc thứ tự dòng (trừ khi `ref_sql` có `ORDER BY`). Tên cột không cần khớp, nhưng thứ tự cột phải khớp.

## 4. Định dạng log (`data/runs/*.jsonl`)

`generate.py` ghi mỗi lượt một dòng JSON:

```json
{
  "task_id": "s0042",
  "seed": 42,
  "level": 2,
  "attempt": 0,
  "model": "qwen2.5-coder:1.5b",
  "temperature": 0.8,
  "prompt": "...",
  "raw_output": "...",
  "passed": false,
  "reason": "wrong_result",
  "verifier_version": "v1",
  "ts": "2026-12-03T10:15:00"
}
```

- `attempt` chạy từ 0 đến k−1 cho mỗi task.
- `kept.jsonl` và `rejected.jsonl` dùng đúng format này. `filter.py` chỉ tách file, không sửa nội dung.
- Không ghi đè file log cũ. Mỗi lần chạy là một file mới: `data/runs/run_<verifier_version>_<timestamp>.jsonl`.
- Dataset cuối chỉ lấy từ lần chạy có `verifier_version` mới nhất.

## 5. Quy ước git

- Mỗi người chỉ sửa file của mình (xem mục 1). `TEAM.md`: chỉ sửa mục cá nhân của mình.
- `git pull` trước khi push.
- Commit nhỏ, message rõ ràng, để làm bằng chứng trong `TEAM.md`.
