# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm: RUA
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được):
- Task nhóm chọn: **Text-to-SQL trên DB SQLite nhỏ.** Model nhận schema + câu hỏi tiếng Việt và viết một câu `SELECT`. Verifier chạy SQL của model và SQL tham chiếu trên DB (mở read-only), so tập kết quả không phụ thuộc thứ tự dòng, rồi chạy lại trên một DB thứ hai có dữ liệu khác để bắt đáp án hardcode. Kết quả là PASS hoặc FAIL kèm lý do (lỗi cú pháp, câu lệnh không phải SELECT, timeout, sai kết quả). Độ khó chỉnh bằng số bảng JOIN, GROUP BY/HAVING và subquery.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Vũ Nam Khánh | 2A202604112 | Environment + Verifier |
|   2 | Vũ Thành | 2A202603930 | Dataset + README (kiêm thử lừa verifier) |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## VuNamKhanh-2A202604112

### Phần việc phụ trách

Phần 1 (environment, verifier). Dự kiến các file: `env.py` (tạo DB SQLite, `reset(seed)` sinh câu hỏi + SQL tham chiếu), `verifier.py` (`verify(task, sql) -> (pass, reason)`), `test_verifier.py`.

### Đóng góp cụ thể

_(Điền sau khi làm: verifier kiểm những điều kiện nào; các ca lừa do Thành đưa ra, verifier chấm gì, vá thế nào.)_

### Bằng chứng

_(Điền sau: đường dẫn file, mã commit, lệnh chạy test verifier.)_

## VuThanh-2A202603930

### Phần việc phụ trách

Phần 2 (sinh, chấm, lọc) và README, kiêm thử lừa verifier. Dự kiến các file: `generate.py` (gọi model, chạy N task × k lượt, ghi log), `filter.py` (lọc và thống kê), `data/kept.jsonl`, `data/rejected.jsonl`, `README.md`.

### Đóng góp cụ thể

_(Điền sau khi làm: model dùng, sinh bao nhiêu, giữ bao nhiêu, vì sao loại; các ca đã thử lừa verifier.)_

### Bằng chứng

_(Điền sau: đường dẫn file, mã commit, lệnh tính lại số sinh / giữ / loại.)_
