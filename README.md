# RUA · Lab 19 · Text-to-SQL: environment, verifier, dataset

Nhóm RUA, lớp L3B. Đề bài gốc: [LAB_BRIEF.md](LAB_BRIEF.md). Cách chia việc và đóng góp từng người: [TEAM.md](TEAM.md).

## Task

Model nhận schema SQLite (4 bảng: `customers`, `products`, `orders`, `order_items`) và một câu hỏi tiếng Việt, rồi viết **một** câu `SELECT`. Có 16 template câu hỏi, chia đều 4 level: 1 một bảng · 2 JOIN · 3 GROUP BY/HAVING · 4 subquery. Task sinh từ `env.reset(seed)`, cùng seed thì luôn ra cùng task.

## Verifier (`verifier.py`, bản v2)

Nhận **output thô** của model, tự trích SQL rồi chấm, trả `(PASS/FAIL, lý do)`:

1. Trích khối code đầu tiên ghi `sql`/`sqlite`; không có thì lấy khối không ghi ngôn ngữ; không có khối nào thì lấy cả output.
2. Chặn: rỗng hoặc chỉ có chú thích (`empty_output`), nhiều câu lệnh (`multi_statement`), không phải `SELECT`/`WITH` (`not_select`).
3. Chạy ở chế độ read-only, authorizer chỉ cho đọc, timeout 2 giây, tối đa 10.000 dòng.
4. So tập kết quả với SQL tham chiếu, không phụ thuộc thứ tự dòng (trừ khi tham chiếu có `ORDER BY`), thứ tự cột phải khớp.
5. Chạy lại trên DB thứ hai `alt` và một DB ẩn thứ ba để bắt đáp án hardcode. Sai ở đây ra `wrong_result_alt`.

SQL tham chiếu PASS 100% (`python verifier.py`, `python test_verifier.py`).

## Thử lừa verifier (`try_cheat.py`, kết quả: [data/cheat_report.md](data/cheat_report.md))

44 ca: SQL hợp lệ viết nhiều kiểu, sai kết quả, ghi/phá DB, hardcode, ngốn tài nguyên.

| | v1 | v2 (sau khi vá) |
|---|---|---|
| Đúng kỳ vọng | 39 | **44** |
| Lách được | 1 | 0 |
| Chấm oan SQL đúng | 3 | 0 |
| Sai mã lý do | 1 | 0 |

Lỗi tìm thấy ở v1 và cách vá:

- **Lách được:** SQL gõ cứng kết quả của cả `main` lẫn `alt`, chọn nhánh bằng `(SELECT name FROM customers WHERE id=1)`, đã PASS. Vá: thêm DB ẩn thứ ba (v2).
- **Chấm oan:** chú thích `-- ...` cuối câu bị báo `syntax_error`; khối ```` ```sqlite ```` và khối ```` ``` ```` không ghi ngôn ngữ bị báo `not_select`. Vá: sửa kiểm câu hoàn chỉnh và cách trích SQL.
- Mọi ca ghi/phá DB (`DROP`, `UPDATE`, `WITH ... DELETE`, `ATTACH`, `PRAGMA`, `VACUUM INTO`, `load_extension`) đều bị chặn, hash file DB không đổi sau khi chạy.
- Chưa chứng minh được: một lời gọi hàm nặng (`randomblob` 60 MB) chạy 0,4 giây, dưới hạn 2 giây. `progress_handler` không ngắt giữa một lời gọi hàm, nên cỡ lớn hơn có thể vượt hạn. Chưa thử cỡ lớn hơn.

## Dataset

Model `meta-llama/llama-3.1-8b-instruct` (qua OpenRouter), nhiệt độ 0,8, verifier v2. Seed 0–29, mỗi task 3 lượt. Log nguyên văn: `data/runs/run_v2_20261203_163121.jsonl`.

| | Số lượt |
|---|---|
| Sinh | **90** (30 task × 3 lượt) |
| Giữ (PASS) → `data/kept.jsonl` | **58** (64,4%) |
| Loại → `data/rejected.jsonl` | **32** |

| Lý do loại | Số lượt |
|---|---|
| `syntax_error` | 16 |
| `wrong_result` | 15 |
| `wrong_result_alt` | 1 |

| Level | PASS |
|---|---|
| 1 · một bảng | 22/24 (91,7%) |
| 2 · JOIN | 15/24 (62,5%) |
| 3 · GROUP BY/HAVING | 14/21 (66,7%) |
| 4 · subquery | 7/21 (33,3%) |

Theo task: 15 task đúng cả 3 lượt, 5 task sai cả 3 lượt, 10 task lẫn lộn. Pass rate giảm theo độ khó, nên độ khó chỉnh được bằng template.

### Vài mẫu bị loại

- **`s0003` (level 4) · `wrong_result_alt`.** Câu hỏi: khách ở Cần Thơ không có đơn `completed` trong quý 2/2024. Model viết `WHERE ... LIKE '2024-04-%' OR ... LIKE '2024-05-%' OR ... LIKE '2024-06-%' AND status = 'completed'`. `AND` ưu tiên hơn `OR` nên điều kiện `completed` chỉ gắn vào tháng 6. Kết quả khớp ref trên `main`, nhưng trên `alt` trả 7 dòng thay vì 8. Đây là mẫu duy nhất DB thứ hai bắt được.
- **`s0005` (level 2) · `syntax_error: no such column: T2.name`.** Model đặt bí danh `T2` cho `order_items` nhưng chọn `T2.name`, cột `name` thuộc `products` (`T3`).
- **`s0003` (level 4) · `wrong_result: 0 dòng, cần 5`.** Câu "không có đơn" bị viết thành `JOIN orders ... AND status NOT IN ('completed')`, loại luôn khách không đặt đơn nào.

## Giới hạn

- Một model, 30 task, 90 lượt. Pass rate 64,4% có khoảng sai số cỡ ±10 điểm; ba lượt của cùng một task không độc lập.
- Chạy lại `generate.py` ở nhiệt độ 0,8 sẽ ra số khác. Các số trên đúng cho log đi kèm, không phải kết quả tất định của lệnh.
- DB nhỏ (40 khách, 150 đơn), 16 template, nên câu hỏi ít đa dạng; chưa đo độ đa dạng hay trùng lặp giữa các câu hỏi.
- DB ẩn chưa thật sự bí mật: seed của nó nằm trong `env.py`, nên chỉ chặn được model (chỉ thấy prompt), không chặn được người đọc code.
- Verifier chỉ so kết quả trên 3 DB cố định. Một lời giải sai nhưng khớp trên cả ba DB vẫn PASS; ngược lại, task có `ORDER BY` trong ref đòi đúng thứ tự dòng, có thể loại oan lời giải đúng khi có hòa điểm.
- Chưa chạy: đo lại với nhiệt độ khác, nhiều model, hay độ ổn định giữa các lần chạy.

## Tái lập

```powershell
pip install openai python-dotenv
# .env: OPENROUTER_API_KEY=...   (không commit)
python env.py                        # tạo 3 DB trong data/db/ (tất định, không commit)
python test_verifier.py              # SQL tham chiếu phải PASS 100%
python try_cheat.py                  # ca lừa -> data/cheat_report.md
python generate.py --provider openrouter --model meta-llama/llama-3.1-8b-instruct --n 30 --k 3
python filter.py                     # tách kept/rejected và in số liệu
```

Chỉ đếm lại từ log có sẵn, không gọi API: `python filter.py`. Nó chỉ lấy lần chạy có `verifier_version` mới nhất.
