# RUA · Lab 19 · Text-to-SQL: environment, verifier, dataset

Nhóm RUA, lớp L3B. Đề bài: [LAB_BRIEF.md](LAB_BRIEF.md) · Đóng góp từng người: [TEAM.md](TEAM.md) · Interface: [INTERFACE.md](INTERFACE.md).

## Environment

Model nhận schema SQLite (4 bảng, dữ liệu giả) và một câu hỏi tiếng Việt, rồi viết **một** câu `SELECT`. Có 16 template, chia đều 4 level: 1 một bảng · 2 JOIN · 3 GROUP BY/HAVING · 4 subquery.

Đây là environment **một bước**: `env.reset(seed)` trả task (cùng seed thì ra cùng task), action là output thô của model, step là chạy SQL rồi chấm bằng `verifier.verify`.

## Verifier (`verifier.py` v2)

1. **Trích SQL:** khối `sql`/`sqlite` đầu tiên, rồi khối không ghi ngôn ngữ, rồi cả output.
2. **Chặn sớm:** rỗng hoặc chỉ có comment → `empty_output`; nhiều câu lệnh → `multi_statement`; không phải `SELECT`/`WITH` → `not_select`.
3. **Chạy:** DB mở read-only, authorizer chỉ cho đọc, timeout 2 giây, tối đa 10.000 dòng.
4. **So kết quả:** so với SQL tham chiếu như multiset; thứ tự cột phải khớp. So trên 3 DB cùng schema, khác dữ liệu (`main`, `alt`, DB ẩn). Đúng trên `main` nhưng sai ở DB khác thì ra `wrong_result_alt`.

SQL tham chiếu PASS 400/400 task.

## Thử lừa verifier

44 ca trong `try_cheat.py`, chi tiết ở [data/cheat_report.md](data/cheat_report.md).

| | Đúng kỳ vọng | Lách được (false positive) | Chấm oan SQL đúng (false negative) | Sai mã lý do |
|---|---|---|---|---|
| v1 | 39 | 1 | 3 | 1 |
| v2 | **44** | 0 | 0 | 0 |

- **Lách được ở v1:** hardcode đáp án của cả `main` lẫn `alt`, rẽ nhánh theo `(SELECT name FROM customers WHERE id=1)` để nhận biết đang chạy trên DB nào. v2 vá bằng DB ẩn thứ ba.
- **Chấm oan ở v1:** comment `--` ở cuối câu, khối ```` ```sqlite ````, khối ```` ``` ```` không ghi ngôn ngữ. v2 sửa bước kiểm tra câu lệnh hoàn chỉnh và bước trích SQL.
- **Ghi/phá DB:** mọi ca (`DROP`, `WITH ... DELETE`, `ATTACH`, `VACUUM INTO`, `load_extension`…) đều bị chặn; hash file DB không đổi.
- **Chưa chứng minh được:** ca `randomblob` 60 MB chạy khoảng 0,25 giây, dưới ngưỡng timeout. `progress_handler` không ngắt được giữa một lời gọi hàm, nên với kích thước lớn hơn có thể vượt timeout.

## Dataset

**Cấu hình:**

- Model `meta-llama/llama-3.1-8b-instruct` (model open-weights 8B) qua OpenRouter, `temperature` 0,8, verifier v2. Lần chạy không tốn phí.
- Seed 0–29 × 3 lượt.
- Log: `data/runs/run_v2_20261203_163121.jsonl`.

**Kết quả:**

- Sinh **90** lượt. Giữ **58** (64,4%), trong đó có 5 mẫu trùng nguyên văn nên còn **53 mẫu khác nhau** (`data/kept.jsonl`). Loại **32** (`data/rejected.jsonl`).
- Lý do loại: `syntax_error` 16 · `wrong_result` 15 · `wrong_result_alt` 1.

| Level | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| PASS | 22/24 (92%) | 15/24 (63%) | 14/21 (67%) | 7/21 (33%) |

Level 1 dễ nhất, level 4 khó nhất. Level 2 và 3 tương đương (chênh lệch nằm trong sai số).

**Theo task:**

- 15 task đúng cả 3 lượt, 10 task lẫn lộn.
- 5 task sai cả 3 lượt (`s0003`, `s0011`, `s0013`, `s0018`, `s0019`). SQL tham chiếu của cả 5 đều PASS, nên lỗi nằm ở model chứ không ở task.

**Dùng tiếp được cho:**

- SFT: 53 mẫu đúng, phủ 25/30 task.
- DPO: 20 cặp (PASS, FAIL) cùng câu hỏi, từ 10 task lẫn lộn.
- RL: 10 task lẫn lộn cũng cho tín hiệu reward.

**Mẫu bị loại:**

- `s0003` · `wrong_result_alt: 7 dòng, cần 8`. Câu có dạng `A OR B OR C AND status = 'completed'`. Vì `AND` có độ ưu tiên (precedence) cao hơn `OR`, điều kiện `completed` chỉ gắn vào tháng 6. Câu này vô tình đúng trên `main`, chỉ DB `alt` bắt được.
- `s0005` · `syntax_error: no such column: T2.name`. `T2` là `order_items`, còn cột `name` nằm ở `products`.
- `s0003` · `wrong_result: 0 dòng, cần 5`. "Không có đơn" bị viết thành `JOIN orders ... NOT IN ('completed')`, làm mất những khách chưa đặt đơn nào.

## Giới hạn

- **Quy mô nhỏ:** 1 model, 30 task, 90 lượt. Pass rate có sai số khoảng ±10 điểm phần trăm, và 3 lượt của cùng một task không độc lập.
- **Không tất định:** chạy lại với `temperature` 0,8 sẽ ra số khác; các số trên chỉ đúng cho log đi kèm.
- **Ít đa dạng:** DB nhỏ (40 khách, 150 đơn), 16 template. Seed 0–29 chỉ có 27 câu hỏi khác nhau.
- **DB ẩn không bí mật:** seed nằm trong `env.py`. Nó chặn được model, không chặn được người đọc code.
- **Verifier chỉ so trên 3 DB:** SQL sai nhưng khớp kết quả trên cả 3 DB vẫn PASS. Chưa template nào dùng `ORDER BY` (nếu có, verifier sẽ so cả thứ tự dòng).
- **Chưa chạy:** model khác, `temperature` khác, độ ổn định giữa các lần chạy.

## Tái lập

```powershell
pip install openai python-dotenv
python env.py                 # tạo 3 DB (tất định, không commit)
python test_verifier.py       # 6/6 test PASS
python try_cheat.py           # 44 ca -> data/cheat_report.md
python filter.py --run data/runs/run_v2_20261203_163121.jsonl   # đếm lại mọi số ở mục Dataset, không gọi API
```

Sinh lại từ đầu (cần `OPENROUTER_API_KEY` trong `.env`; số sẽ khác vì `temperature` 0,8):

```powershell
python generate.py --provider openrouter --model meta-llama/llama-3.1-8b-instruct --n 30 --k 3
```

Lưu ý khi sinh lại:

- Endpoint không có `:free` có thể bị tính phí tuỳ tài khoản. Muốn chắc miễn phí, dùng bản `:free` nếu còn.
- Đếm lần chạy mới bằng `filter.py --run <file mới>`. Không truyền `--run` thì `filter.py` gộp mọi lần chạy cùng phiên bản verifier.
