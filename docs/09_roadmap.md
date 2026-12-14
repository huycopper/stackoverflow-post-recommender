# 09. Kế hoạch

Cập nhật lần cuối: **23/10/2026**. Ngày báo cáo tiến độ và báo cáo cuối **chưa có**. Khi có thì thêm vào đây và vào [02](02_course_requirements.md#mốc-thời-gian).

Đánh dấu `[x]` khi xong, ghi tên người nhận sau mỗi mục.

## Giai đoạn 0: Chuẩn bị (tuần 23/10)

- [x] Tạo repo chung và các docs context. (Huy Copper)
- [ ] Mời cả nhóm vào repo. (Huy Copper)
- [x] Đăng ký key StackApps (app 41381, key `api-collector` hết hạn khoảng 21/01/2027, lưu trong `.env` trên máy Huy Copper). (Huy Copper)
- [ ] Hỏi TA về việc đổi nguồn dữ liệu sang Stack Overflow, và Stack Overflow có tính là mạng xã hội không. (?)
- [ ] Chốt người cho phần "Training + viết báo cáo". (Nam, Hoàng)

## Giai đoạn 1: Thu thập dữ liệu

- [x] Bộ thu thập qua API: quota, backoff, chạy tiếp được khi dừng, lưu raw. (Huy Copper)
- [x] Lấy mẫu kèm câu trả lời, comment và quan hệ trùng (`config/collect_sample.toml`, 24/10), tổng cộng 403 request. (Huy Copper)
  - 1.210 câu hỏi, 308 cặp trùng.
  - 9.223 câu trả lời, đủ so với `answer_count`.
  - 20.893 comment: comment của câu trả lời đủ; comment của câu hỏi được 3.856 trên 4.157, vì 80 câu API không trả comment.
- [ ] Gửi mẫu cho bên model, chốt data contract lên **1.0**. (ETL + Hung)
  - [x] Hung gửi định dạng đầu vào model mong muốn (23/10): mảng JSON gồm `title`, `body`, `comments`, `tags`. Đã ghi vào data contract 0.3.
  - [ ] Xuất mẫu theo định dạng này rồi gửi Hung kiểm tra. (Huy Copper)
- [x] Lần thu thập đầy đủ đầu tiên (24–25/10, `config/collect.toml`: tag `python`, 10 trang seed). Tốn 2.185 request, dữ liệu 60 MB trong `data/raw/` trên máy Huy Copper, tóm tắt ở `data/exports/full_summary_20261025.json`. (Huy Copper)
  - **10.011 câu hỏi**: 1.000 seed, 100 background, còn lại là câu liên kết và câu gốc. 2.451 câu bị đóng vì trùng, ra **2.972 cặp trùng**, đủ cả câu gốc.
  - 50.271 câu trả lời: thiếu 1 câu so với `answer_count`, ở 2 câu hỏi.
  - Comment: 87.898 comment của câu trả lời (đủ). 29.460 trên 30.835 comment của câu hỏi, vì có 353 câu API không trả comment. 1.578 comment làm lộ đáp án, cần lọc.
  - 76% câu hỏi có comment. Trong các câu trùng, 1.750 trên 2.451 câu (71%) có comment.
  - Cả 100 batch `linked` đều chạm giới hạn 3 trang. Muốn thêm câu trùng thì tăng `seed_pages_per_tag` rồi chạy tiếp.
- [x] Thu thập càng nhiều càng tốt (D10): 100 trang seed, xong lúc 22:12 ngày 25/10 sau 3 lần chạy (13.103 request), dữ liệu 376 MB trong `data/raw/`, tóm tắt ở `data/exports/full_summary_20261026.json`. (Huy Copper)
  - **93.704 câu hỏi**: 10.000 seed, 100 background, còn lại là câu liên kết và câu gốc. 20.103 câu bị đóng vì trùng, ra **23.470 cặp trùng**. Thiếu 3 câu gốc vì đã bị xóa.
  - 257.960 câu trả lời: thiếu 1 câu so với `answer_count`.
  - Comment: 392.490 comment của câu trả lời (đủ). 254.893 trên 258.630 comment của câu hỏi, vì có 935 câu API không trả comment. 14.986 comment làm lộ đáp án, cần lọc.
  - 76% câu hỏi có comment. Trong các câu trùng, 15.402 trên 20.103 câu (77%) có comment.
  - Đã dừng thu thập và tắt lịch 22:00 ngày 26/10 (D11). Muốn lấy thêm thì tăng `seed_pages_per_tag` hoặc thêm tag, rồi bật lại lịch.
- [x] Xuất dữ liệu để khám phá: `data/flat/*.parquet` và `data/exports/explore_20261026.xlsx` (26/10). (Huy Copper)
- [ ] Gửi file Excel và `data/flat/` cho Nguyễn Huy. (Huy Copper)
- [ ] Xem dữ liệu, tìm insight, chốt các bước làm sạch. (Nguyễn Huy, nhận việc từ 26/10, D12)

## Giai đoạn 2: Làm sạch, tích hợp, EDA

- [x] Các bước làm sạch và `cleaning_stats.json`. (Nguyễn Huy, 13/11/2026: xem D14 trong [decisions.md](decisions.md))
- [x] Ghép `documents.json` và `documents.parquet` theo [04](04_data_contract.md) mục 3. (Nguyễn Huy)
- [x] EDA và biểu đồ trong `reports/eda/`. (Nguyễn Huy)
- [x] Chạy lại làm sạch và link-leak trên bản 300 trang seed (21/11/2026): 310.722 câu sạch. (Nguyễn Huy)

## Giai đoạn 3: Nộp bài

- [ ] Báo cáo viết, đủ các mục ở [02](02_course_requirements.md). (báo cáo)
- [ ] Slide và demo 15 phút. (cả nhóm)
- [ ] `Readme.txt` và file zip source code. (ETL + model)
- [ ] Hoàn thiện bảng thư viện sử dụng ở [06](06_architecture.md#thư-viện-sử-dụng). (cả nhóm)
