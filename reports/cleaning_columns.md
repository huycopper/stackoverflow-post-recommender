# Làm sạch dữ liệu: đã làm gì với từng cột

Tóm tắt bước làm sạch (pipeline PySpark, `python -m so_recommender.clean all`) theo từng bảng và từng cột. Số liệu lấy từ lần chạy ngày **21/11/2026** trên bản **300 trang seed** (`reports/cleaning_stats.json`). Quyết định và lý do chi tiết: [docs/05_cleaning_pipeline.md](../docs/05_cleaning_pipeline.md), [docs/decisions.md](../docs/decisions.md) (D17, D18).

Quy ước dùng trong file:
- **Loại**: dòng bị bỏ, ghi vào `data/clean/rejected/` kèm mã lý do.
- **Sửa**: giá trị được đổi, dòng vẫn giữ.
- **Gắn cờ**: giá trị giữ nguyên, tên cột được ghi vào `warning_fields` của dòng (hoặc cột cờ riêng như `is_low_info`) để người dùng dữ liệu tự lọc.

## Tổng quan

| Bảng | Raw (dòng) | Sau khử trùng | Sạch (dòng) |
|---|---:|---:|---:|
| `questions.parquet` | 641.027 | 311.963 | **310.722** |
| `answers.parquet` | 664.072 | 664.067 | **661.846** |
| `comments.parquet` | 1.779.551 | 1.776.601 | **1.714.387** |
| `documents.parquet` / `documents.json` | | | **310.722** (225.477 có comment) |
| `duplicate_pairs.parquet` | | | **77.157** cặp (76.427 cặp có cả hai đầu) |

### Các bước áp dụng cho cả bảng

| Bước | Làm gì | Câu hỏi | Câu trả lời | Comment |
|---|---|---:|---:|---:|
| 1. Khử trùng bản ghi | Một ID có thể được lấy nhiều lần (lỗi lặp trang của `linked` trước 14/11, câu link tới nhiều seed, lấy lại). Giữ bản có `fetched_at` mới nhất, vì trạng thái bài có thể đổi giữa hai lần lấy | −329.064 | −5 | −2.950 |
| 2. Chuẩn hóa | Làm sạch từng cột (xem bên dưới). Dòng vi phạm ràng buộc bắt buộc bị loại | −1 | 0 | −7.848 |
| 3. Lọc chất lượng | Câu `score <= -5` (−1.208); bản đăng lại y hệt tiêu đề, chữ và code (−32, giữ bản tốt nhất) | −1.240 | | |
| 4. Lọc comment lộ đáp án | Comment khớp mẫu "duplicate of", "possible duplicate", "does this answer your question", "this question is similar to", "already has an answer" (so trên chữ đã bỏ thẻ HTML) | | | −46.717 |
| 5. Comment lặp trong bài | Cùng nội dung, cùng bài: giữ comment có ID nhỏ nhất | | | −369 |
| 6. Bỏ dòng mồ côi | Câu trả lời mà câu hỏi đã bị loại; comment mà bài cha đã bị loại | | −2.221 | −7.280 |
| 7. Tính lại số đếm | `answer_count`, `comment_count` đếm lại từ dữ liệu đã giữ, không dùng số của API | ✓ | | |

Chi tiết số comment lộ đáp án theo mẫu (một comment có thể khớp nhiều mẫu): "duplicate of" 24.314, "possible duplicate" 21.734, "does this answer your question" 20.429, "this question is similar to" 579, "already has an answer" 109.

## 1. `questions.parquet` (310.722 dòng)

| Cột | Kiểu | Nguồn (raw) | Đã làm gì | Số liệu |
|---|---|---|---|---|
| `question_id` | int64 | `question_id` | Ép kiểu số nguyên, bắt buộc ≥ 1. Khóa để khử trùng (bước 1) | 0 dòng lỗi |
| `title` | string | `title` | Giải mã ký tự HTML (`&quot;` → `"`, `&#39;` → `'`), gộp khoảng trắng thành một dòng. **Loại** nếu rỗng hoặc dài hơn 300 ký tự | **Sửa** 36.399 tiêu đề có ký tự HTML |
| `body_text` | string | `body` (HTML) | Bóc HTML thành chữ thường; **tách khối `<pre><code>` sang `body_code`**, code chèn trong câu (`<code>`) giữ lại như chữ. Xóa khung "Possible Duplicate:" mà Stack Overflow tự chèn ở đầu body câu trùng cũ. Thay link tới câu hỏi/câu trả lời Stack Exchange khác bằng `[link]` (thẻ `<a>` và URL trần; code giữ nguyên). **Loại** nếu không parse được hoặc rỗng cả chữ lẫn code. **Gắn cờ** nếu chỉ có code (`CODE_ONLY`) hoặc chữ dưới 30 ký tự (`SHORT_TEXT`) | **Sửa** 43.735 body thay link, 1.207 body xóa khung; **gắn cờ** 373 chỉ có code, 331 body ngắn; **loại** 1 dòng thiếu body |
| `body_code` | list[string] | tách từ `body` | Danh sách khối code, giữ nguyên văn (không thay link, không đổi khoảng trắng) | |
| `tags` | list[string] | `tags` | Viết thường, cắt khoảng trắng, **đổi tag đồng nghĩa sang tag chính** theo bảng 5.332 cặp `from_tag → to_tag` (ví dụ `selenium → selenium-webdriver`), bỏ tag rỗng và tag lặp (giữ thứ tự). **Loại** nếu không còn tag nào | **Sửa** 8.380 câu có tag đồng nghĩa |
| `score` | int32 | `score` | Ép kiểu số nguyên (có thể âm). Câu `score <= -5` bị **loại** ở bước lọc chất lượng (ngưỡng trong `config/clean.toml`) | **Loại** 1.208 câu |
| `view_count` | int32 | `view_count` | Ép kiểu, bắt buộc ≥ 0 | |
| `answer_count` | int32 | đếm lại | **Tính lại** từ `answers.parquet` sau làm sạch. Số của API (`answer_count`) chỉ dùng để đối chiếu, không xuất ra | |
| `comment_count` | int32 | đếm lại | **Tính lại** = số comment **dưới câu hỏi** còn lại sau lọc lộ đáp án và mồ côi. API báo nhiều hơn số giữ được ở 50.573 câu (comment đã xóa, comment lộ đáp án bị lọc), ít hơn ở 9 câu | |
| `creation_date` | timestamp (UTC) | `creation_date` (Unix giây) | Đổi sang timestamp UTC. **Loại** nếu trước 01/07/2008 hoặc ở tương lai | 0 dòng lỗi |
| `is_closed_duplicate` | bool | suy ra | `true` khi `closed_reason` là `Duplicate` hoặc `exact duplicate` (tên cũ, trước khoảng 2013; danh sách trong `config/clean.toml`) | 68.265 câu `true` (1.704 câu `exact duplicate`) |
| `closed_reason` | string | `closed_reason` | Cắt khoảng trắng, giữ nguyên giá trị. **Gắn cờ** `CLOSED_NOT_AS_DUPLICATE` khi bị đóng vì lý do khác (off-topic, needs details…): giữ lại vì vẫn có thể là câu hỏi tốt | **Gắn cờ** 5.161 câu |
| `link` | string | `link` | Giải mã HTML, gộp khoảng trắng. **Loại** nếu dài hơn 2.000 ký tự | |
| `warning_fields` | list[string] | sinh ra | Tên các cột của dòng có cờ cảnh báo (ví dụ `["body_text", "tags"]`) | |

Không xuất ra nhưng có kiểm tra: `owner.user_type` (**gắn cờ** 7.660 câu do tài khoản đã bị xóa, tên cột xuất hiện trong `warning_fields`), `closed_date`, `answer_count`/`comment_count` gốc của API.

## 2. `answers.parquet` (661.846 dòng)

| Cột | Kiểu | Nguồn (raw) | Đã làm gì | Số liệu |
|---|---|---|---|---|
| `answer_id` | int64 | `answer_id` | Ép kiểu, ≥ 1, khóa khử trùng | −5 bản lặp |
| `question_id` | int64 | `question_id` | Ép kiểu. Câu trả lời của câu hỏi không còn trong bảng câu hỏi bị **loại** (mồ côi) | **Loại** 2.221 |
| `body_text` | string | `body` (HTML) | Giống `body_text` của câu hỏi: bóc HTML, tách code, thay link Stack Exchange bằng `[link]`, gắn cờ chỉ có code / ngắn | **Sửa** 94.402 thay link; **gắn cờ** 29.050 ngắn, 13.261 chỉ có code |
| `body_code` | list[string] | tách từ `body` | Khối code nguyên văn | |
| `score` | int32 | `score` | Ép kiểu (có thể âm) | |
| `is_accepted` | bool | `is_accepted` | Ép kiểu boolean, bắt buộc | 25,7% được chấp nhận |
| `creation_date` | timestamp (UTC) | `creation_date` | Như câu hỏi | |
| `warning_fields` | list[string] | sinh ra | Như câu hỏi | |

Có kiểm tra `owner.user_type`: **gắn cờ** 9.278 câu trả lời của tài khoản đã xóa.

## 3. `comments.parquet` (1.714.387 dòng)

| Cột | Kiểu | Nguồn (raw) | Đã làm gì | Số liệu |
|---|---|---|---|---|
| `comment_id` | int64 | `comment_id` | Ép kiểu, ≥ 1, khóa khử trùng | −2.950 bản lặp |
| `post_id` | int64 | `post_id` | ID của bài cha (câu hỏi hoặc câu trả lời). Bài cha không còn thì comment bị **loại** | **Loại** 7.280 mồ côi |
| `post_type` | string | suy từ endpoint | `question` (từ `question_comments`) hoặc `answer` (từ `answer_comments`) | 777.323 dưới câu hỏi |
| `question_id` | int64 | suy ra | Với comment dưới câu trả lời: ID câu hỏi của câu trả lời đó. Để gom comment theo câu hỏi | |
| `text` | string | `body` (HTML) | Thay link Stack Exchange bằng `[link]` **hai lượt** (trên HTML gốc, rồi trên chữ đã bóc để bắt URL bị cắt đôi); bóc HTML; bỏ cặp ký tự vô hình U+200C U+200B mà Stack Overflow chèn giữa từ dài. **Loại** nếu rỗng hoặc **chỉ còn `[link]`** (`ONLY_LINK`) | **Sửa** 188.628 thay link; **loại** 7.848 chỉ có link |
| `score` | int32 | `score` | Ép kiểu | |
| `creation_date` | timestamp (UTC) | `creation_date` | Như câu hỏi | |
| `is_low_info` | bool | sinh ra | **Gắn cờ** comment ít thông tin, **không loại**: ≤ 2 từ (`SHORT`); hoặc ≤ 20 từ và khớp mẫu đòi thêm thông tin ("please edit/provide…", "minimal example", "what have you tried", "welcome to Stack Overflow"); hoặc câu mẫu của hàng đợi duyệt bài ("Your answer could be improved…", "As it's currently written, your answer is unclear…") | 39.601 comment (3,8% dưới câu hỏi, 1,1% dưới câu trả lời) |
| `low_info_reasons` | list[string] | sinh ra | Lý do gắn cờ (một comment có thể có nhiều lý do) | SHORT 17.838; asks for details 17.253; minimal example 1.734; answer could be improved 1.344; what have you tried 1.052; answer is unclear 812; welcome 474 |
| `warning_fields` | list[string] | sinh ra | Như câu hỏi | |

Ngoài ra: comment lộ đáp án bị **loại** 46.717 (bước 4), comment lặp trong bài **loại** 369 (bước 5). Có kiểm tra `owner.user_type`: **gắn cờ** 32.854 comment của tài khoản đã xóa.

## 4. `documents.parquet` / `documents.json` (310.722 dòng, bảng cho bên model)

Một document cho mỗi câu hỏi sạch, ghép từ `questions` và `comments`:

| Cột | Lấy từ | Ghi chú |
|---|---|---|
| `question_id` | `questions.question_id` | |
| `title` | `questions.title` | |
| `body` | `questions.body_text` | Chỉ chữ, không có code |
| `comments` | `comments.text` với `post_type = question` | Sắp theo thời gian; danh sách rỗng nếu không có comment (85.245 câu) |
| `comments_low_info` | `comments.is_low_info` | Cùng thứ tự với `comments`, để bỏ comment ít thông tin nếu muốn |
| `tags` | `questions.tags` | Đã đổi tag đồng nghĩa |

## 5. `duplicate_pairs.parquet` (77.157 dòng)

Sinh bằng `scripts/duplicate_pairs.py` từ `closed_details.original_questions` trong raw (bản mới nhất của mỗi câu), vì bảng sạch không giữ ánh xạ câu trùng (D17).

| Cột | Ý nghĩa |
|---|---|
| `duplicate_id`, `original_id` | Câu bị đóng vì trùng và câu gốc của nó |
| `duplicate_in_clean`, `original_in_clean`, `both_in_clean` | Mỗi đầu có còn trong `questions.parquet` không; dùng cặp `both_in_clean` (76.427) |
| `closed_date` | Thời điểm câu trùng bị đóng (UTC) |
| `n_originals` | Số câu gốc của câu trùng (6.908 câu trùng có nhiều hơn một gốc) |
| `n_duplicates_of_original` | Số câu trùng trỏ tới câu gốc đó (nhiều nhất 912) |

## 6. `rejected/`

Mọi dòng bị loại ở bước 2–6, theo từng bảng, kèm bước (`step`) và mã lý do (`REQUIRED_VALUE_MISSING`, `ONLY_LINK`, `SCORE_TOO_LOW`, `DUPLICATE_TEXT`, `QUESTION_NOT_IN_CLEAN`, `POST_NOT_IN_CLEAN`, mẫu comment lộ đáp án…). Dùng để kiểm tra có dòng nào bị loại nhầm.

## Những gì cố ý không làm

- **Không lọc theo ngôn ngữ:** câu có chữ không phải Latin đều là câu tiếng Anh có ví dụ bằng chữ nước ngoài (D18).
- **Không lọc theo độ dài:** body ngắn hoặc chỉ có code chỉ gắn cờ.
- **Không loại comment ít thông tin:** chỉ gắn cờ, vì chưa đo được tác động lên model.
- **Không sửa `data/raw/`:** raw chỉ ghi thêm; mọi bước đọc raw và ghi sang `data/clean/`.
- **Không chia train/val/test, không tạo cặp huấn luyện** trong pipeline (D17). `duplicate_pairs.parquet` là bảng tham chiếu, chưa chia.
