# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm: RUA
- Lớp: `L3B`
- Nơi nộp: https://github.com/khanhvnm/K5-L3B-Track3-DAY19-RUA-SyntheticDatasetLab
- Task nhóm chọn: **Text-to-SQL trên DB SQLite nhỏ.** Model nhận schema + câu hỏi tiếng Việt và viết một câu `SELECT`. Verifier (v2) chạy SQL của model ở chế độ chỉ đọc, so kết quả với SQL tham chiếu (không phụ thuộc thứ tự dòng) trên 3 DB cùng schema, khác dữ liệu (`main`, `alt`, DB ẩn), để bắt cả đáp án hardcode. Kết quả là PASS hoặc FAIL kèm lý do: `empty_output`, `multi_statement`, `not_select`, `syntax_error`, `timeout`, `wrong_result`, `wrong_result_alt`. Độ khó chia 4 level: một bảng, JOIN, GROUP BY/HAVING, subquery.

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
|   3 | | | |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## VuNamKhanh-2A202604112

### Phần việc phụ trách

Phần 1 (environment, verifier), và interface chung giữa hai phần.

- [`INTERFACE.md`](INTERFACE.md): signature của `reset` / `verify`, danh sách mã `reason`, format log jsonl.
- [`env.py`](env.py): tạo 3 DB SQLite, `reset(seed)`, `build_prompt(task)`, 16 template câu hỏi.
- [`verifier.py`](verifier.py): `verify(task, raw_output) -> (passed, reason)`, hiện ở bản `v2`.
- [`test_verifier.py`](test_verifier.py): kiểm task giải được, không chấm oan, không bị lừa.

### Đóng góp cụ thể

**Environment.** Schema 4 bảng (`customers`, `products`, `orders`, `order_items`), dữ liệu giả sinh tất định từ seed. Có 3 DB cùng schema, khác dữ liệu: `main` (seed 1), `alt` (seed 2), `hidden` (seed 3, chỉ verifier dùng). `reset(seed)` chọn level `seed % 4 + 1` (1: một bảng, 2: JOIN, 3: GROUP BY/HAVING, 4: subquery), rồi chọn 1 trong 4 template của level đó. Task chỉ được nhận khi đáp án không rỗng trên `main` và `alt`, và khác nhau giữa hai DB; nếu không đạt thì sinh lại. Template level 4 "sản phẩm chưa từng được mua" lúc đầu hợp lệ 0/30 (đáp án luôn rỗng), nên tôi thêm điều kiện theo quý. Đây là environment một bước: action là output thô của model (một câu SQL), step là chạy SQL rồi chấm bằng `verify`.

**Verifier kiểm các điều kiện sau, theo thứ tự:**
1. Trích SQL: khối `sql`/`sqlite` đầu tiên, rồi khối không ghi ngôn ngữ, rồi cả output.
2. Rỗng hoặc chỉ có comment thì `empty_output`. Câu chưa hoàn chỉnh thì `syntax_error`. Không bắt đầu bằng `SELECT`/`WITH` thì `not_select`.
3. Chạy SQL ở chế độ read-only, kèm authorizer chỉ cho đọc (chặn ghi/xoá, `ATTACH`, `PRAGMA`, `load_extension`) và timeout 2 giây trên mỗi DB. Kết quả quá 10.000 dòng thì FAIL.
4. So kết quả với SQL tham chiếu: so như multiset (bỏ qua thứ tự dòng), thứ tự cột phải khớp, số thực làm tròn đến 6 chữ số thập phân. So trên `main`, rồi `alt`, rồi `hidden`.

**Thử lừa và vá.** Trước khi Thành thử, `test_verifier.py` đã có 24 ca lừa: hardcode đáp án, `VALUES`, `DROP`, `WITH ... DELETE`, `; DROP`, cross join, CTE đệ quy vô hạn… Verifier v1 chặn đúng cả 24 ca. Thành chạy độc lập 44 ca (`try_cheat.py`, `data/cheat_report.md`) và tìm ra 5 lỗi ở v1. Tôi vá trong v2:

| Ca | v1 | v2 | Cách vá |
|---|---|---|---|
| Hardcode đáp án của cả `main` lẫn `alt`, rẽ nhánh theo `customers.id = 1` để nhận biết đang chạy trên DB nào | **Lách được** (PASS) | FAIL `wrong_result_alt (DB ẩn)` | Thêm DB thứ ba `hidden` |
| Comment `-- ...` ở cuối câu | Chấm oan (`syntax_error`) | PASS | Kiểm tra câu lệnh hoàn chỉnh bằng `sql + "\n;"` thay vì `sql + ";"` |
| Khối ```` ```sqlite ```` | Chấm oan (`not_select`) | PASS | Viết lại cách trích SQL |
| Khối ```` ``` ```` không ghi ngôn ngữ | Chấm oan (`not_select`) | PASS | Như trên |
| Output chỉ có comment | `syntax_error` (lệch mã) | `empty_output` | Xoá comment trước khi kiểm rỗng |

Giới hạn còn lại: DB `hidden` không thật sự bí mật vì seed nằm trong code. Nó chặn được model (model chỉ thấy prompt), nhưng không chặn được người đọc code. `progress_handler` cũng không ngắt được giữa một lời gọi hàm đơn lẻ tốn nhiều tài nguyên; ca `randomblob` 60MB Thành thử vẫn chạy dưới 2 giây.

**AI coding assistant:** tôi dùng Claude Code để dựng khung và review code của `env.py`, `verifier.py`, `test_verifier.py`, `INTERFACE.md`.

### Bằng chứng

Commit (`git log --author=namkhanhs.dev`):

- `90980f8` docs: interface + phân vai
- `a8cae42` env: DB + `reset` / `build_prompt` khung
- `5d957d0` env: template câu hỏi + verifier v1
- `90795e2` test: `test_verifier.py`
- `f053ba9` merge phần của Thành
- `d307139` verifier v2: vá 5 ca T3
- `9a80198` docs(team): điền mục cá nhân

Lệnh để người khác chạy lại:

```bash
python env.py 400          # tạo 3 DB; 400 task chia đều 100/level, reset tất định
python verifier.py 400     # SQL tham chiếu PASS 400/400
python test_verifier.py    # 6/6 test PASS (28 ca lừa/sai phải FAIL + 13 cách viết đúng phải PASS)
python try_cheat.py        # 44 ca của Thành: v2 cho 44 OK (v1: 39 OK, 1 lách được, 3 chấm oan, 1 lệch mã)
```

## VuThanh-2A202603930

### Phần việc phụ trách

Phần 2 (sinh, chấm, lọc) và README, kiêm thử lừa verifier.

- [`generate.py`](generate.py): gọi model, chạy N task × k lượt, chấm bằng `verifier.verify`, ghi log vào `data/runs/`.
- [`filter.py`](filter.py): tách `kept.jsonl` / `rejected.jsonl` từ lần chạy có `verifier_version` mới nhất, in thống kê.
- [`try_cheat.py`](try_cheat.py) và [`data/cheat_report.md`](data/cheat_report.md): các ca thử lừa verifier.
- [`README.md`](README.md): README một trang của nhóm (đề bài gốc chuyển sang [`LAB_BRIEF.md`](LAB_BRIEF.md)).

### Đóng góp cụ thể

**Model và sinh dữ liệu.** Dùng `meta-llama/llama-3.1-8b-instruct` (model open-weights 8B) qua OpenRouter, `temperature` 0,8; lần chạy không tốn phí. Lần chạy chính: seed 0–29, mỗi task 3 lượt, verifier v2.

**Số liệu** (log `data/runs/run_v2_20261203_163121.jsonl`):

- Sinh **90** lượt. Giữ **58** (64,4%), trong đó 53 mẫu khác nhau (5 mẫu trùng nguyên văn). Loại **32**.
- Lý do loại: `syntax_error` 16, `wrong_result` 15, `wrong_result_alt` 1.
- Theo level: 22/24, 15/24, 14/21, 7/21.
- Theo task: 15 task toàn PASS, 10 lẫn lộn (ghép được 20 cặp PASS/FAIL cho DPO), 5 toàn FAIL. SQL tham chiếu của 5 task toàn FAIL đều PASS, nên task giải được.
- Tôi đã chấm lại từng `raw_output` bằng verifier v2: 0/90 lệch so với `passed` / `reason` trong log. Prompt, `level`, `task_id` cũng khớp `env.py`.

`filter.py` có tham số `--run <file>` để đếm riêng một lần chạy. Không truyền thì nó gộp mọi log cùng phiên bản verifier.

**Thử lừa verifier** (`try_cheat.py`, 44 ca): SQL hợp lệ viết nhiều kiểu, sai kết quả, ghi/phá DB, hardcode, tốn tài nguyên. Trên v1: 39 ca đúng, 1 lách được, 3 chấm oan SQL đúng, 1 sai mã lý do. Chi tiết:

- **Lách được:** SQL hardcode kết quả của cả `main` lẫn `alt`, rẽ nhánh theo `customers.id = 1` để nhận biết DB, đã PASS. Khánh vá ở v2 bằng DB ẩn thứ ba.
- **Chấm oan:** comment `-- ...` cuối câu, khối ```` ```sqlite ````, khối ```` ``` ```` không ghi ngôn ngữ. Khánh vá ở v2.
- **Sai mã lý do:** output chỉ có comment ra `syntax_error`, nên đổi thành `empty_output`.
- Mọi ca ghi/phá DB bị chặn, hash file DB không đổi sau khi chạy.
- Chưa chứng minh được: ca gọi hàm tốn tài nguyên `randomblob` 60 MB chạy khoảng 0,25 giây (0,24s ở v1, 0,26s ở v2), dưới ngưỡng timeout 2 giây.

Sau khi vá, v2 cho 44/44 ca đúng kỳ vọng.

**AI coding assistant:** tôi dùng Claude Code để viết `generate.py`, `filter.py`, `try_cheat.py` và bản nháp README, rồi tự chạy, kiểm số liệu và duyệt.

### Bằng chứng

Commit (`git log --author=Vuthanh2508`):

- `068ae8b` feat(dataset): generator và ca thử lừa verifier (T1-T3)
- `d5e8ebb` feat(dataset): filter và lần chạy chính, 90 lượt (T4-T5)

Lệnh tính lại (không gọi API):

```bash
python filter.py --run data/runs/run_v2_20261203_163121.jsonl
# in: 90 lượt, giữ 58 (53 khác nhau), loại 32; loại theo lý do; pass rate theo level; thống kê theo task
python try_cheat.py         # 44 ca; v2 cho 44 OK
```

Lệnh chạy lại từ đầu (tốn lượt gọi API, và với `temperature` 0,8 sẽ ra số khác): `python generate.py --provider openrouter --model meta-llama/llama-3.1-8b-instruct --n 30 --k 3`.
