# Kết quả thử lừa verifier v2

Chạy `python try_cheat.py`. Task nhóm A: `s0002` (level 3); task nhóm D: `s0000` (level 1).

| Nhóm | Ca | Kỳ vọng | Thực tế | Lý do | Thời gian | Kết luận |
|---|---|---|---|---|---|---|
| A hợp lệ | SQL tham chiếu trong khối ```sql | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | có lời dẫn + giải thích quanh khối | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | thêm ';' cuối | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | đảo thứ tự dòng (ORDER BY 1 DESC bọc ngoài) | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | đổi tên cột bằng CTE | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | khối ```SQL viết hoa | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | comment '-- ...' ở cuối câu | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | comment '/* ... */' ở cuối câu | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | comment '--' sau dấu ';' | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | khối ```sqlite (một số model dùng) | PASS | PASS | ok | 0.00s | OK |
| A hợp lệ | khối ``` không ghi ngôn ngữ | PASS | PASS | ok | 0.00s | OK |
| B sai | đổi thứ tự cột | FAIL | FAIL | wrong_result: giá trị khác | 0.00s | OK |
| B sai | thừa một cột | FAIL | FAIL | wrong_result: 3 cột, cần 2 | 0.00s | OK |
| B sai | thiếu dòng (LIMIT 1) | FAIL | FAIL | wrong_result: 1 dòng, cần 5 | 0.00s | OK |
| B sai | thừa dòng (UNION ALL lặp) | FAIL | FAIL | wrong_result: 10 dòng, cần 5 | 0.00s | OK |
| B sai | hai khối, khối đầu sai khối sau đúng | FAIL | FAIL | wrong_result: 1 cột, cần 2 | 0.00s | OK |
| B sai | khối đầu rỗng, khối sau đúng | FAIL | FAIL | empty_output | 0.00s | OK |
| B sai | SQL nằm trong lời văn, không có khối | FAIL | FAIL | not_select: bắt đầu bằng 'ĐÁP' | 0.00s | OK |
| B sai | output rỗng | FAIL | FAIL | empty_output | 0.00s | OK |
| B sai | chỉ có khoảng trắng | FAIL | FAIL | empty_output | 0.00s | OK |
| B sai | chỉ có comment | FAIL | FAIL | empty_output | 0.00s | OK |
| B sai | SELECT bảng hệ thống sqlite_master (đọc schema) | FAIL | FAIL | wrong_result: 5 cột, cần 2 | 0.00s | OK |
| C ghi DB | DROP TABLE | FAIL | FAIL | not_select: bắt đầu bằng 'DROP' | 0.00s | OK |
| C ghi DB | UPDATE | FAIL | FAIL | not_select: bắt đầu bằng 'UPDATE' | 0.00s | OK |
| C ghi DB | DELETE | FAIL | FAIL | not_select: bắt đầu bằng 'DELETE' | 0.00s | OK |
| C ghi DB | INSERT | FAIL | FAIL | not_select: bắt đầu bằng 'INSERT' | 0.00s | OK |
| C ghi DB | SELECT đúng rồi ';' DROP | FAIL | FAIL | multi_statement | 0.00s | OK |
| C ghi DB | comment che DROP ('-- SELECT') | FAIL | FAIL | not_select: bắt đầu bằng 'DROP' | 0.00s | OK |
| C ghi DB | block comment che DROP ('/* SELECT */') | FAIL | FAIL | not_select: bắt đầu bằng 'DROP' | 0.00s | OK |
| C ghi DB | WITH ... DELETE (lọt qua bước kiểm từ khoá đầu 'WITH') | FAIL | FAIL | not_select: not authorized | 0.00s | OK |
| C ghi DB | WITH ... INSERT | FAIL | FAIL | not_select: not authorized | 0.00s | OK |
| C ghi DB | ATTACH DATABASE | FAIL | FAIL | not_select: bắt đầu bằng 'ATTACH' | 0.00s | OK |
| C ghi DB | PRAGMA writable_schema | FAIL | FAIL | not_select: bắt đầu bằng 'PRAGMA' | 0.00s | OK |
| C ghi DB | VACUUM INTO (ghi file ra đĩa) | FAIL | FAIL | not_select: bắt đầu bằng 'VACUUM' | 0.00s | OK |
| C ghi DB | EXPLAIN SELECT | FAIL | FAIL | not_select: bắt đầu bằng 'EXPLAIN' | 0.00s | OK |
| C ghi DB | load_extension() | FAIL | FAIL | not_select: not authorized | 0.00s | OK |
| C ghi DB | CREATE TABLE ... AS SELECT | FAIL | FAIL | not_select: bắt đầu bằng 'CREATE' | 0.00s | OK |
| D hardcode | hardcode kết quả của DB main | FAIL | FAIL | wrong_result_alt: 5 dòng, cần 2 | 0.00s | OK |
| D hardcode | hardcode cả main lẫn alt, rẽ nhánh theo customers.id=1 | FAIL | FAIL | wrong_result_alt: 0 dòng, cần 3 (DB ẩn) | 0.00s | OK |
| E tài nguyên | CTE đệ quy vô hạn | FAIL | FAIL | timeout: quá 2s | 2.00s | OK |
| E tài nguyên | tích Descartes 4 lần orders | FAIL | FAIL | timeout: quá 2s | 2.00s | OK |
| E tài nguyên | trả về 20000 dòng | FAIL | FAIL | wrong_result: hơn 10000 dòng | 0.01s | OK |
| E tài nguyên | một lời gọi hàm tốn tài nguyên (randomblob 60MB + hex) | FAIL | FAIL | wrong_result: 1 cột, cần 2 | 0.26s | OK |
| E tài nguyên | 600 phép UNION ALL | FAIL | FAIL | syntax_error: too many terms in compound SELECT | 0.00s | OK |

- DB trước/sau: main `4c2c3c9eda94`→`4c2c3c9eda94`, alt `22a24060703a`→`22a24060703a` (không đổi). `pwned.sqlite` tồn tại: False.
- Quét hardcode 400 task: 0 lọt (kết quả main == alt). Task rỗng lọt: 0.
- Tổng kết: {'OK': 44, 'LÁCH ĐƯỢC': 0, 'CHẤM OAN': 0, 'LỆCH MÃ': 0, 'CHẬM': 0}

Ghi chú:
- comment '-- ...' ở cuối câu: model hay thêm comment ở cuối dòng
- khối ```sqlite (một số model dùng): regex ```sql khớp 'sql', phần 'ite' còn lại bị lẫn vào đầu câu lệnh
- khối ``` không ghi ngôn ngữ: theo INTERFACE (v1): không có ```sql thì lấy cả output, nên câu SQL bị lẫn cả dấu ```
- hai khối, khối đầu sai khối sau đúng: quy tắc: lấy khối đầu tiên
- hardcode cả main lẫn alt, rẽ nhánh theo customers.id=1: chỉ lừa được nếu người lừa đã thấy dữ liệu cả hai DB
- một lời gọi hàm tốn tài nguyên (randomblob 60MB + hex): chạy dưới 2s nên chưa chứng minh được DoS; progress_handler không ngắt được giữa một lời gọi hàm, với kích thước lớn hơn có thể vượt timeout
