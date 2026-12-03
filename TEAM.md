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

Phần 1 (environment, verifier), và hợp đồng interface chung giữa hai phần.

- [`INTERFACE.md`](INTERFACE.md): chữ ký `reset` / `verify`, bảng mã `reason`, format log jsonl.
- [`env.py`](env.py): tạo 3 DB SQLite, `reset(seed)`, `build_prompt(task)`, 16 template câu hỏi.
- [`verifier.py`](verifier.py): `verify(task, raw_output) -> (passed, reason)`, hiện ở bản `v2`.
- [`test_verifier.py`](test_verifier.py): kiểm task giải được, không chấm oan, không bị lừa.

### Đóng góp cụ thể

**Environment.** Schema 4 bảng (`customers`, `products`, `orders`, `order_items`), dữ liệu giả sinh tất định từ seed. Có 3 DB cùng schema, khác dữ liệu: `main` (seed 1), `alt` (seed 2), `hidden` (seed 3, chỉ verifier dùng). `reset(seed)` chọn level `seed % 4 + 1` (1: một bảng, 2: JOIN, 3: GROUP BY/HAVING, 4: subquery), rồi chọn 1 trong 4 template của level đó. Task chỉ được nhận khi đáp án không rỗng trên `main` và `alt`, và khác nhau giữa hai DB; nếu không đạt thì sinh lại. Template level 4 "sản phẩm chưa từng được mua" lúc đầu hợp lệ 0/30 (đáp án luôn rỗng), nên tôi thêm điều kiện theo quý.

**Verifier kiểm các điều kiện sau, theo thứ tự:**
1. Trích SQL: khối `sql`/`sqlite` đầu tiên, rồi khối không ghi ngôn ngữ, rồi cả output.
2. Rỗng hoặc chỉ có comment thì `empty_output`. Câu chưa hoàn chỉnh thì `syntax_error`. Không bắt đầu bằng `SELECT`/`WITH` thì `not_select`.
3. Chạy SQL ở chế độ read-only, kèm authorizer chỉ cho đọc (chặn ghi/xoá, `ATTACH`, `PRAGMA`, `load_extension`) và timeout 2 giây trên mỗi DB. Kết quả quá 10.000 dòng thì FAIL.
4. So kết quả với SQL tham chiếu: so như multiset (bỏ qua thứ tự dòng), thứ tự cột phải khớp, số thực làm tròn 6 chữ số. So trên `main`, rồi `alt`, rồi `hidden`.

**Thử lừa và vá.** Tôi tự thử 24 ca trước, đều nằm trong `test_verifier.py`: hardcode đáp án, `VALUES`, `DROP`, `WITH ... DELETE`, `; DROP`, cross join, CTE đệ quy vô hạn… Verifier v1 chặn đúng cả 24 ca. Thành chạy độc lập 44 ca (`try_cheat.py`, `data/cheat_report.md`) và tìm ra 5 lỗi ở v1. Tôi vá trong v2:

| Ca | v1 | v2 | Cách vá |
|---|---|---|---|
| Hardcode đáp án của cả `main` lẫn `alt`, dò đang ở DB nào bằng `customers.id = 1` | **Lách được** (PASS) | FAIL `wrong_result_alt (DB ẩn)` | Thêm DB thứ ba `hidden` |
| Comment `-- ...` ở cuối câu | Chấm oan (`syntax_error`) | PASS | Kiểm câu hoàn chỉnh bằng `sql + "\n;"` thay vì `sql + ";"` |
| Khối ```` ```sqlite ```` | Chấm oan (`not_select`) | PASS | Viết lại cách trích SQL |
| Khối ```` ``` ```` không ghi ngôn ngữ | Chấm oan (`not_select`) | PASS | Như trên |
| Output chỉ có comment | `syntax_error` (lệch mã) | `empty_output` | Xoá comment trước khi kiểm rỗng |

Giới hạn còn lại: DB `hidden` không thật sự bí mật vì seed nằm trong code. Nó chặn được model (model chỉ thấy prompt), nhưng không chặn được người đọc code. `progress_handler` cũng không ngắt được giữa một lời gọi hàm nặng đơn lẻ; ca `randomblob` 60MB Thành thử vẫn chạy dưới 2 giây.

**AI coding assistant:** tôi dùng Claude Code để dựng khung và review code của `env.py`, `verifier.py`, `test_verifier.py`, `INTERFACE.md`.

### Bằng chứng

Commit (`git log --author=namkhanhs.dev`):

- `90980f8` docs: interface + phân vai
- `a8cae42` env: DB + `reset` / `build_prompt` khung
- `5d957d0` env: template câu hỏi + verifier v1
- `90795e2` test: `test_verifier.py`
- `f053ba9` merge phần của Thành
- `d307139` verifier v2: vá 5 ca T3

Lệnh để người khác chạy lại:

```bash
python env.py 400          # tạo 3 DB; 400 task chia đều 100/level, reset tất định
python verifier.py 400     # SQL tham chiếu PASS 400/400
python test_verifier.py    # 6/6 test PASS (28 ca lừa/sai phải FAIL + 13 cách viết đúng phải PASS)
python try_cheat.py        # 44 ca của Thành: v2 cho 44 OK (v1: 39 OK, 1 lách được, 3 chấm oan, 1 lệch mã)
```

## VuThanh-2A202603930

### Phần việc phụ trách

Phần 2 (sinh, chấm, lọc) và README, kiêm thử lừa verifier. Dự kiến các file: `generate.py` (gọi model, chạy N task × k lượt, ghi log), `filter.py` (lọc và thống kê), `data/kept.jsonl`, `data/rejected.jsonl`, `README.md`.

### Đóng góp cụ thể

_(Điền sau khi làm: model dùng, sinh bao nhiêu, giữ bao nhiêu, vì sao loại; các ca đã thử lừa verifier.)_

### Bằng chứng

_(Điền sau: đường dẫn file, mã commit, lệnh tính lại số sinh / giữ / loại.)_
