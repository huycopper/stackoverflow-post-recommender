# Nhật ký quyết định

Mỗi quyết định ghi: **ngày, quyết định, lý do, người chốt**. Không xóa mục cũ. Nếu thay đổi thì thêm mục mới ghi "thay thế Dx".

## Đã chốt

### D1. Đề tài: gợi ý bài viết dựa trên nội dung và comment (14/10/2026)
- **Quyết định:** làm hệ thống gợi ý top-K bài viết dùng nội dung và comment. Đã đăng ký qua form Project Registration DS ([01](01_project_brief.md)).
- **Lý do:** có câu hỏi nghiên cứu rõ ràng (comment có giúp ích không), có thể đánh giá định lượng, và bao được các bài giảng từ crawl tới evaluation.
- **Người đề xuất:** Hung. Ý tưởng recommender system ban đầu là của Huy Copper (11/10). Cả nhóm đồng ý.

### D2. Nguồn dữ liệu: Stack Overflow thay cho Facebook/Reddit (14/10/2026)
- **Quyết định:** dùng Stack Overflow.
- **Lý do:** có sẵn quan hệ câu hỏi trùng để làm nhãn đúng. Subreddit chỉ là nhãn yếu, vì một subreddit có nhiều chủ đề, còn bài liên quan lại có thể nằm ở các subreddit khác nhau. Gán nhãn bằng LLM thì tốn chi phí.
- **Người đề xuất:** Nguyễn Huy. Hung đồng ý.

### D3. Các câu trả lời của TA (16/10/2026)
- Pháp lý không phải tiêu chí chấm. Cách thu thập nào cũng được. **Bắt buộc có bước làm sạch thật sự**, nếu không sẽ bị trừ khoảng 20%. Khi trình bày phải nêu khó khăn với dữ liệu. Chi tiết ở [02](02_course_requirements.md).

### D4. Phân công theo tỉ lệ 2 – 1 – 2 (17/10/2026)
- **Quyết định:** 2 người ETL kiêm EDA, 1 người nghiên cứu và viết code model, 2 người training và viết báo cáo. Xem [08](08_team_workflow.md).
- **Lý do (Hung):** có AI hỗ trợ thì khối lượng của 1 người làm model tương đương 2 người làm ETL. Training tốn thời gian vì phải treo máy rồi mới đọc kết quả và sửa.

### D5. Lấy dữ liệu qua API chính thức của Stack Exchange, không lách chống bot (19/10/2026)
- **Quyết định:** dùng `api.stackexchange.com`. Không scrape HTML và không bypass Cloudflare bằng giả cookie hay fingerprint.
- **Lý do:** stackoverflow.com bị Cloudflare chặn. Lách chống bot vừa khó vừa không nên làm. TA xác nhận gọi API được tính là bước thu thập. Dữ liệu API vẫn là HTML thô nên vẫn đủ việc làm sạch ([05](05_cleaning_pipeline.md)).
- **Người đề xuất:** Huy Copper. Hung đồng ý.

### D6. Repo chung mới (23/10/2026)
- **Quyết định:** dùng repo `huycopper/stackoverflow-post-recommender` làm repo chung, bắt đầu từ đầu. Repo `44444huy/DataScience_20261` không dùng nữa.
- **Người chốt:** Huy Copper.

### D7. Thiết kế bộ thu thập (24/10/2026)
- **Quyết định:** bộ thu thập chỉ dùng thư viện chuẩn của Python. Lấy mẫu theo thứ tự seed (câu vote cao) → linked (câu trùng trỏ tới seed) → background → originals → answers/comments. Lưu raw nguyên văn, data contract lên 0.2 cho lớp raw.
- **Lý do:** ai cũng chạy được mà không cần cài thêm. Đi từ các câu hỏi "kinh điển" cho ra nhiều cặp trùng với ít request. Chi tiết ở [03](03_data_source.md).
- **Người làm:** Huy Copper.

### D8. Không cắt câu trả lời và comment (24/10/2026)
- **Quyết định:** batch câu trả lời và comment được gom theo `answer_count`/`comment_count` (khoảng 500 mục mỗi batch) và lấy hết mọi trang. Thêm lệnh `repair` để lấy bù dữ liệu cũ bị thiếu.
- **Lý do:** cách cũ (100 ID, tối đa 5 trang) làm mẫu ngày 24/10 chỉ có 4.120 trên 9.222 câu trả lời. Cấu hình `C+Cm` cần comment của câu trả lời đầy đủ, còn báo cáo cần số liệu đúng.
- **Người làm:** Huy Copper.

### D9. Định dạng đầu vào model (23/10/2026)
- **Quyết định:** dữ liệu đưa cho bên model là một **mảng JSON**, mỗi phần tử gồm `title`, `body`, `comments` (danh sách chuỗi) và `tags` (danh sách chuỗi). Ghi trong data contract 0.3 ([04](04_data_contract.md), mục 3).
- **Lý do:** bên model cần một định dạng thống nhất để mỗi bên làm một phần ("thống nhất format data dùng cho model xong mỗi bên làm 1 thành phần").
- **Người chốt:** Hung (nhóm Messenger, 23/10/2026 20:37). ETL đề xuất thêm `question_id`, `split`, `answers` và file nhãn `qrels.json`, đang chờ Hung xác nhận.

### D10. Thu thập càng nhiều càng tốt, chạy tự động mỗi ngày (25/10/2026)
- **Quyết định:** tăng `seed_pages_per_tag` lên 100 và chạy bộ thu thập lúc 22:00 mỗi ngày bằng Task Scheduler trên máy Huy Copper ([03](03_data_source.md#chạy-tự-động-mỗi-ngày)). Việc làm sạch để sau, khi Huy Copper và Nguyễn Huy đã xem dữ liệu và tìm insight.
- **Lý do:** Hung chưa biết cần bao nhiêu dữ liệu, và đề xuất "chạy crawl tự động, cho hết data thô vào 1 chỗ rồi viết code xử lý song song". Quota giới hạn 10.000 request/ngày nên phải chạy qua nhiều ngày.
- **Người chốt:** Huy Copper, theo đề xuất của Hung.

### D11. Dừng thu thập, chuyển sang khám phá dữ liệu (26/10/2026)
- **Quyết định:** dừng ở 100 trang seed (93.704 câu hỏi, 23.470 cặp trùng) và tắt lịch 22:00 (Disabled, chưa xóa). Xuất dữ liệu ra `data/flat/*.parquet` và một file Excel thống kê kèm mẫu, để Huy Copper và Nguyễn Huy xem rồi thống nhất các bước làm sạch.
- **Lý do:** dữ liệu đã đủ cho đề tài, với khoảng 20 nghìn câu trùng làm query. Các bước làm sạch cần được chọn dựa trên insight từ dữ liệu thật ([05](05_cleaning_pipeline.md)).
- **Người chốt:** Huy Copper.

### D12. Nguyễn Huy phụ trách khám phá dữ liệu và làm sạch (26/10/2026)
- **Quyết định:** từ 26/10, Nguyễn Huy làm tiếp phần xem dữ liệu, tìm insight, chốt và cài đặt các bước làm sạch ([05](05_cleaning_pipeline.md)). Đầu vào là `data/flat/*.parquet` và `data/exports/explore_20261026.xlsx` từ D11.
- **Lý do:** Huy Copper đã làm xong phần thu thập và xuất dữ liệu. Nguyễn Huy nhận làm tiếp phần làm sạch.
- **Người chốt:** Nguyễn Huy và Huy Copper.

### D13. Lấy thêm bảng tag đồng nghĩa (29/10/2026)
- **Quyết định:** thêm bước `tag_synonyms` vào bộ thu thập, lấy **toàn bộ** bảng tag đồng nghĩa của Stack Overflow (5.332 cặp `from_tag → to_tag`, 54 request). Xuất thành `data/flat/tag_synonyms.parquet` và sheet "Tag đồng nghĩa" trong file Excel explore.
- **Lý do:** Nguyễn Huy đề xuất dùng bảng này để quy tag về tag chính. Lấy bảng rất rẻ, và hóa ra cần thật: dữ liệu vẫn còn 157 tag đồng nghĩa trên 2.290 câu hỏi (2,4%), ví dụ `selenium` (1.233 câu), dù trước đó tưởng Stack Overflow đã đổi hết ([03](03_data_source.md#các-endpoint-đang-dùng)). Hai cấu hình `C` và `C+Cm` chỉ dùng văn bản nên không bị ảnh hưởng. Lấy toàn bộ bảng thay vì chỉ lấy theo tag trong dữ liệu, vì tốn số request tương đương mà bảng lại đầy đủ.
- **Người chốt:** Huy Copper.

### D14. Thu thập thêm: 200 trang seed (29/10/2026)
- **Quyết định:** tăng `seed_pages_per_tag` từ 100 lên 200 (thêm 10.000 câu hỏi kinh điển cùng các câu liên kết tới chúng) và chạy tiếp bộ thu thập. Thay thế phần "dừng thu thập" của D11.
- **Lý do:** dự phòng trường hợp bước làm sạch loại bỏ nhiều dòng. Nguyễn Huy đề xuất "crawl hết các row" của các bảng. Lấy toàn bộ tag `python` (khoảng 2,2 triệu câu) thì cần khoảng 2 tháng quota, nên chọn mức gấp đôi, mất khoảng 1,5 ngày quota (100 trang trước tốn 13.157 request cho 93.704 câu). Seed sau trang 100 ít "kinh điển" hơn, nên số câu trùng tăng chậm hơn số câu hỏi.
- **Người chốt:** Huy Copper.

### D15. Giao dữ liệu raw `.jsonl.gz` cho bên làm sạch, bỏ bản Parquet phẳng khỏi đường chính (29/10/2026)
- **Quyết định:** dữ liệu gửi cho Nguyễn Huy là **response nguyên văn của API**: nén `data/raw/` (các file `.jsonl.gz`, có cả `tag_synonyms`) thành một file zip rồi gửi qua Drive. Bước `explore flatten` (`data/flat/*.parquet`) chỉ để xem nhanh, không còn là đầu vào của bước làm sạch. Mục này thay thế phần "đầu vào" của D12.
  - Bước làm sạch đọc thẳng từ raw và **giữ đủ mọi trường**, vì EDA cần. Làm sạch xong mới trích các trường bên model cần (`documents.json`, D9). Nếu dữ liệu quá nhiều cho việc train thì lấy một phần nhỏ.
  - Nguyễn Huy viết code làm sạch rồi đẩy lên repo, Huy Copper pull về chạy được trên máy có dữ liệu mới nhất.
  - Lần gửi đầu: 29/10 lúc 14:30, file `data/exports/so_raw_jsonl_20261029.zip` (394 MB, gồm `raw/`, `README_DATA.md`, `manifest.json`), là dữ liệu 100 trang seed của D11 cộng bảng tag đồng nghĩa của D13. Khi D14 chạy xong thì nén và gửi lại theo cùng cách.
- **Lý do:** Nguyễn Huy muốn lấy đủ mọi trường để làm EDA, rồi mới tách theo schema Hung cần ("làm sạch các thứ xong mới extract mấy cái của hùng"). Bản phẳng đã tự khử trùng theo ID, trong khi đây lại là một bước làm sạch cần ghi số liệu ([05](05_cleaning_pipeline.md), bước 3).
- **Người chốt:** Nguyễn Huy và Huy Copper (Messenger, 29/10/2026).

### D16. Sửa lỗi phân trang của `linked` rồi thu thập tiếp (14/11/2026)
- **Quyết định:** thu thập tiếp **song song** với việc làm sạch. Nguyễn Huy dựng pipeline làm sạch trên bản 100 trang seed đã gửi, khi có dữ liệu mới thì chạy lại pipeline. Trước khi lấy thêm, sửa bước `linked`, rồi theo thứ tự:
  1. Bước `linked` chuyển từ lật `page` sang lật theo cửa sổ ngày tạo (`sort=creation` + `todate`), như mô tả ở [03](03_data_source.md#endpoint-linked-bỏ-qua-page-tìm-ra-ngày-31102026-sửa-ngày-14112026).
  2. Chạy `repair` để đưa lại vào hàng đợi 8.760 seed (876 batch) có câu `linked` bị cắt ở 100 câu, rồi `run` để lấy phần còn thiếu cùng câu gốc, câu trả lời và comment của chúng.
  3. Sau đó mới tăng `seed_pages_per_tag` lên quá 200 và bật lại lịch 22:00.
- **Lý do:** từ 31/10 nhóm thống nhất chưa crawl lại, chỉ sửa khi cần thêm nhãn. Nay Huy Copper muốn lấy thêm dữ liệu. Nếu chỉ tăng số trang mà không sửa thì các batch mới vẫn bị cắt ở 100 câu, và mỗi batch phí 2 request cho trang 2, 3. Bước 2 cho nhiều nhãn nhất trên mỗi request, vì seed ở các trang đầu là câu kinh điển nhất.
  - Ước tính bằng cách lấy mẫu 30 batch với `filter=total` (14/11): mỗi batch có khoảng 340 câu liên kết theo `total`. Con số `total` cao hơn số API thật sự trả về khoảng 17% (câu 38987: 453 so với 374). Vậy cả 876 batch có khoảng **250 nghìn câu liên kết**, trong đó khoảng 160 nghìn câu chưa có, tốn khoảng 3.000 request.
  - Tính cả câu trả lời và comment (khoảng 0,11 request mỗi câu hỏi, theo lần chạy D14) thì tổng cộng cỡ **20 nghìn request, khoảng 2 ngày quota**. Với tỉ lệ khoảng 15% câu trùng như câu 38987, có thể được thêm cỡ 20 nghìn câu trùng.
- **Người chốt:** Huy Copper. Cần báo lại cả nhóm, vì quyết định này thay thỏa thuận "chưa crawl lại" ngày 31/10.
- **Kết quả (16/11/2026):** bước 2 xong sau 2 tối (14–15/11), tốn khoảng 12.250 request, ít hơn ước tính. Được **275.903 câu hỏi** và **69.773 cặp trùng** (thêm 35.120, nhiều hơn ước tính). Không batch nào chạm giới hạn 50 cửa sổ. Bước 3: ngày 16/11 Huy Copper chốt tăng `seed_pages_per_tag` lên **300**, lịch 22:00 lấy tiếp.

*D17 và D18 trước đây mang số D13 và D14; đổi số ngày 14/12/2026 khi gộp với `main`. Các commit cũ còn dùng số cũ.*

### D17. Chỉ làm sạch và EDA: bỏ ánh xạ câu trùng và việc chia tập (05/11/2026)
- **Quyết định:** phần việc này dừng ở làm sạch và EDA. Pipeline không còn tạo `duplicate_pairs`, `duplicate_groups`, `splits`, `qrels.json` và trường `split`. Đầu ra là `questions`, `answers`, `comments`, `rejected/` và `documents` ở cả hai dạng `documents.json`, `documents.parquet`. Data contract lên 0.4 ([04](04_data_contract.md)). Thay thế phần "chia theo nhóm trùng" và file nhãn đề xuất trong D9.
- **Lý do:** việc chia train/val/test và phần model do người khác phụ trách.
- **Hệ quả:**
  - Ánh xạ câu trùng tới câu gốc vẫn lấy lại được từ `closed_details.original_questions` trong `data/raw/` ([10](10_raw_data_metadata.md)). Code cũ nằm trong lịch sử git.
  - Vẫn giữ bước lọc comment "Possible duplicate of…", cột `is_closed_duplicate` và `closed_reason`.
  - `documents.parquet` xuất song song với `documents.json` (định dạng D9) cho tới khi chốt một định dạng.
- **Người chốt:** Nguyễn Huy.

### D18. Lọc chất lượng: loại câu hỏi score ≤ −5 (12/11/2026)
- **Quyết định:** bước lọc chất lượng ([05](05_cleaning_pipeline.md), bước 4) loại câu hỏi có `score <= -5`. Ngưỡng ở `config/clean.toml`, mục `[quality]`.
- **Lý do (số liệu lần chạy 12/11/2026, 93.704 câu trước khi lọc):**

  | Nhóm score | Số câu | Đóng vì trùng | Đóng vì lý do khác | Không có code |
  |---|---:|---:|---:|---:|
  | ≤ −5 | 286 | 43% | 21,3% | 24% |
  | −4 đến −1 | 8.669 | 41% | 5,8% | 18% |
  | ≥ 0 | 84.749 | 19% | 1,1% | 18% |

  - Câu ≤ −5 bị đóng vì lý do khác "trùng" (thiếu chi tiết, không hợp với trang, hỏi quá rộng) nhiều gấp khoảng 20 lần câu điểm không âm. Đây phần nhiều là câu hỏi kém thật.
  - Câu điểm âm nói chung có tỉ lệ là câu trùng gấp đôi, vì người hỏi không tự tìm trước. Hạ ngưỡng xuống −3 (loại 1.643 câu) hay −1 (8.955 câu) sẽ loại nhiều chính loại câu mà đề tài quan tâm, nên chỉ loại nhóm bị chê rất nặng.
- **Khi có thêm dữ liệu:** pipeline tự tính lại bảng trên ở `score_profile` trong `reports/cleaning_stats.json` (trước khi lọc). Xem lại ngưỡng nếu các tỉ lệ thay đổi nhiều.
- **Kiểm tra lại ngưỡng −5 bằng bảng theo từng mức điểm (16/11/2026).** `score_profile` giờ có một dòng cho mỗi điểm (−1 đến −6, "≤ −7", "≥ 0"). Tỉ lệ câu đóng vì lý do khác tăng dần khi điểm giảm: 1,1% (≥ 0), 4,0% (−1), 7,0% (−2), 10,3% (−3), 13,4% (−4), 19,7% (−5), 12,3% (−6), 33,8% (≤ −7); tỉ lệ câu đóng vì trùng gần như phẳng ở 40–45% với mọi điểm âm. **Không có điểm gãy rõ ở −5**: −5 là một lựa chọn trong dải tăng dần (và mẫu nhỏ: n = 142, 73, 71), không phải ngưỡng tự nhiên. Hạ ngưỡng xuống −3 hay −2 sẽ loại thêm chủ yếu câu trùng, thứ đề tài cần. Biểu đồ: `fig11_score_profile.png` do EDA sinh.
- **Không lọc theo ngôn ngữ.** Có 97 câu chứa chữ không phải Latin (Nga, Trung, Nhật, Hàn, Ả Rập). Đọc mẫu trong file Excel và trên web thì đều là câu tiếng Anh, chữ nước ngoài chỉ là ví dụ trong nội dung (xử lý Unicode, xóa dấu tiếng Ả Rập, lỗi encoding). Luật thử "≥ 20% chữ không phải Latin" bắt 4 câu và cả 4 đều là câu tiếng Anh, tức chỉ bắt nhầm. Stack Overflow bản tiếng Anh bắt buộc viết tiếng Anh (các thứ tiếng khác có trang riêng như ru.stackoverflow.com). Cũng không sửa ký tự trong văn bản (đổi chữ Nga trông giống Latin, chuẩn hóa NFKC): từ lẫn hai loại chữ chỉ có ở 50 câu và phần lớn là tiếng Việt, ký hiệu toán học; còn NFKC đổi cả `x²` thành `x2`. Nếu lần crawl sau có câu nước ngoài thật thì thêm một bộ nhận diện ngôn ngữ chung, không thêm luật cho từng thứ tiếng.
- **Câu hỏi trùng y hệt: giữ bản tốt hơn, không giữ bản đăng trước.** Có 20 nhóm câu cùng tiêu đề và chữ. Cả 20 đều là người hỏi đăng lại câu của mình sau vài giờ đến vài ngày: bản đăng trước luôn có 0 câu trả lời và điểm 0, bản đăng lại thường có câu trả lời, 3 bản đăng lại bị đóng vì trùng. Câu 78839271 (bản đăng trước) mở trên web báo "Page not found" (12/11/2026), dù API vẫn trả về cả 40 câu. Vì vậy bản được giữ là bản bị đóng vì trùng, rồi bản có nhiều câu trả lời hơn (`answer_count` của API), rồi điểm cao hơn, rồi bản mới hơn. Phải giống cả code: 1 nhóm có chữ giống nhưng code khác nên không bị tính là bản sao.
- **Không lọc theo độ dài câu hỏi.** Câu ngắn thường dồn ý vào tiêu đề và code (105 câu chỉ có code, 84 câu có 1–4 từ kèm code), câu dài chỉ là kể chi tiết hơn; đọc mẫu thì cả hai đều là câu hỏi hợp lệ. Câu kém thật đã được cộng đồng chấm âm hoặc đóng, và đã có luật riêng cho hai trường hợp đó. Chỉ giữ cờ cảnh báo `CODE_ONLY`, `SHORT_TEXT` từ bước chuẩn hóa. Câu không có chữ lẫn code thì vẫn loại (`EMPTY_BODY`, 0 câu trong lần chạy này).
- **Câu bị đóng vì lý do khác "trùng": chỉ gắn cờ** (`CLOSED_NOT_AS_DUPLICATE` ở `closed_reason`), không loại. Nhóm này lẫn hai loại rất khác nhau: "Needs details or clarity" (308 câu, điểm trung vị −1, lượt xem trung vị 237) là câu kém, còn "Opinion-based" và các lý do cũ trước khoảng 2013 như "not constructive" (284 câu, điểm trung vị 22–97, lượt xem trung vị 26.000–77.000) là những câu nổi tiếng bị đóng khi luật của trang thay đổi. 92–100% câu trong nhóm có câu trả lời. Câu kém nặng nhất đã bị luật score ≤ −5 loại.
- **Bài của tài khoản không còn tồn tại (`owner.user_type = does_not_exist`): chỉ gắn cờ.** Điểm, tỉ lệ trùng, tỉ lệ có câu trả lời, lượt xem, tỉ lệ được chấp nhận đều gần như giống các bài khác. API không phân biệt được người dùng tự xóa hay bị xóa; tên hiển thị dạng "user12345" cũng không có nghĩa là tài khoản đã xóa (đó có thể chỉ là tên mặc định).
- **Link trong comment tới câu hỏi hoặc câu trả lời khác thay bằng `[link]`** ([05](05_cleaning_pipeline.md), bước 2). Chữ của link thường là tiêu đề câu được trỏ tới; 2.306 trên 19.979 câu trùng (11,5%, đo 12/11 trước khi sửa luật lộ đáp án; đo lại 16/11 bằng `scripts/link_leak.py`: 2.051 câu, 10,3%) có comment trỏ thẳng tới câu gốc, nên `C+Cm` sẽ chứa sẵn đáp án. Thay cho mọi comment như nhau để bước làm sạch không cần dùng ánh xạ câu trùng (D17); không xóa cả comment để giữ phần chữ người dùng tự viết. Cùng lúc sửa lỗi luật lọc comment lộ đáp án: so mẫu trên nội dung đã bỏ thẻ HTML (84 comment kiểu "Does <a…>this</a> answer your question?" từng lọt qua).
- **Mở rộng luật thay link (13/11/2026):** áp cho cả body câu hỏi và body câu trả lời, và cho link tới mọi trang Stack Exchange (meta.stackoverflow.com, superuser.com, *.stackexchange.com...). Đo ngày 13/11: 13.487 câu hỏi (14,4%) có link trong body, trong đó 301 câu trùng trỏ thẳng tới câu gốc của nó; 32.366 câu trả lời (12,6%) có link. Link trong body nằm trong cả `C` lẫn `C+Cm`, nên không thay thì cả hai cấu hình đều có thể chứa sẵn tiêu đề câu gốc. Link meta không lộ đáp án nhưng là nhiễu (tên miền và dãy số, nhiều câu không liên quan dẫn cùng một trang hướng dẫn). Code trong khối `<pre>` giữ nguyên.
- **Comment chỉ có link sang câu hỏi khác: loại** (`ONLY_LINK`). Ở dữ liệu ngày 05/11, 1.684 trên 3.515 comment chỉ có 1 từ là một URL Stack Overflow trần. Sau khi thay link, các comment này chỉ còn `[link]`, không còn nội dung, nên xử lý như comment rỗng (khoảng 2.000 comment). Comment chỉ có link ra ngoài Stack Overflow (github, blog...) thì giữ, có cờ `is_low_info`.
- **Cờ `is_low_info` giữ là cờ, không loại**, và ghi thêm cột `low_info_reasons` (`SHORT` hoặc tên mẫu câu khớp) để người dùng dữ liệu lọc được từng loại. Lý do: comment kiểu "please edit your question to provide…" chỉ đòi thêm thông tin chứ không mô tả vấn đề, và cùng một khuôn câu ở nhiều câu hỏi không liên quan, nên có thể tạo độ giống giả khi đưa comment vào model. Đây là giả thuyết, chưa đo tác động; gắn cờ để so sánh được kết quả khi giữ và khi bỏ chúng. Lưu ý (đo 14/11/2026): cùng khuôn câu chứ không trùng nguyên văn, vì trong 236.350 comment dưới câu hỏi có 230.837 văn bản khác nhau và chỉ 35 văn bản xuất hiện nguyên văn ở từ 20 câu hỏi trở lên (1,2% số comment). Sau bước thay link, "Related: [link]" và các biến thể ("See [link]"…) trùng nguyên văn ở khoảng 1.500 comment; chúng ≤ 2 từ nên đã có cờ.
- **`documents` có thêm `comments_low_info`** (13/11/2026): danh sách nhãn `is_low_info` song song với `comments`, để bên dùng `documents` thử được việc bỏ comment ít thông tin mà không phải ghép lại từ `comments.parquet`. Chỉ thêm trường, không đổi hay xóa trường cũ.
- **Mẫu câu chỉ tính khi comment ≤ 20 từ** (13/11/2026). Mẫu "asks for details" khớp 11.699 comment, trung vị 22 từ; đọc mẫu theo độ dài thì comment ≤ 20 từ hầu như chỉ đòi thêm chi tiết, còn comment dài hơn thường có góp ý thật phía sau câu "Can you…" (ví dụ "Can you give the output of echo $SHELL. I suspect that your shell does not load ~/.bashrc…"). Câu mẫu tự sinh của hàng đợi duyệt bài thì gắn cờ ở mọi độ dài.
- **Thêm "This question is similar to" vào danh sách comment lộ đáp án** (374 comment): đây là bản mới (từ khoảng 2024) của comment tự sinh "Possible duplicate of…".
- **Xóa khung "Possible Duplicate:" cũ ở đầu body câu hỏi** (13/11/2026). Trước khoảng 2013, Stack Overflow tự chèn vào đầu body câu bị đóng vì trùng một khung trích dẫn "Possible Duplicate: <link câu gốc>". Trong 109 body có cụm "possible duplicate" hoặc "this question already has", 79 là khung này và bị xóa (cờ `DUPLICATE_BANNER_REMOVED` ở `body_text`). 30 câu còn lại là người hỏi tự viết (ví dụ "Edit: I don't think this is a possible duplicate of…") nên giữ. Khung này không phải chữ người hỏi viết, và vẫn báo hiệu câu là câu trùng dù link đã thành `[link]`.
- **Comment lặp trong cùng một bài: loại bản sau, giữ comment có id nhỏ nhất** (147 comment, 0,02%). 81% là cùng một người viết, phần lớn cách nhau ≤ 10 phút: hoặc bấm gửi hai lần, hoặc dẫn liền nhiều link "Related: [link]" mà sau khi thay link thì giống hệt nhau (vì vậy số comment lặp tăng từ 72 lên khoảng 150 sau bước thay link). Bỏ một bản không làm mất chữ nào của bài, lại tránh một cụm chữ bị tính nhiều lần.
- **Chạy lại trên bản 300 trang seed (21/11/2026):** zip `so_raw_jsonl_20261119.zip` chứa đủ dữ liệu cũ; file trùng tên giống hệt `data/raw` nên chỉ thêm 18 file mới. Pipeline không cần sửa cho hai kiểu response của `questions_linked` (khử trùng theo ID giữ bản `fetched_at` mới nhất). Kết quả: 311.963 câu thô thành **310.722 câu sạch**, 661.846 câu trả lời, 1.714.387 comment. Luật không đổi: loại 1.208 câu `score <= -5`, 32 bản sao y hệt, 46.717 comment lộ đáp án, 369 comment lặp trong bài. `score_profile` giữ cùng dạng (đóng vì lý do khác: 1,1% ở ≥ 0, 18,7% ở −5, 26,0% ở ≤ −7; đóng vì trùng 39–45% với mọi điểm âm), vẫn không có điểm gãy, nên **giữ ngưỡng −5**. Link-leak đo lại: 6.644 trên 66.561 câu trùng (10,0%).
- **Tính cả `exact duplicate` là câu trùng (25/11/2026).** `exact duplicate` là tên cũ (đến khoảng 2013) của lý do đóng "Duplicate". Trước đây `[duplicates].closed_reasons` chỉ có `Duplicate`, nên 1.704 câu `exact duplicate` bị tính là "câu khác" trong EDA và không có trong file cặp trùng, dù cả 1.711 câu loại này trong raw đều có `closed_details.original_questions`. Nay thêm vào `config/clean.toml`; `scripts/link_leak.py` dùng cột `is_closed_duplicate` thay vì so chuỗi, `scripts/duplicate_pairs.py` dùng cùng danh sách. Kết quả: 68.265 câu trùng (22,0%, trước 66.561), 77.157 cặp (76.427 cặp có cả hai đầu), link-leak 7.027 câu (10,3%). Luật lọc và số dòng các bảng không đổi; không cần thu thập lại. Hạn chế: bộ thu thập (`collect`) chỉ lấy câu gốc cho `closed_reason == "Duplicate"`, nên 138 trên 1.868 cặp `exact duplicate` có câu gốc không có trong raw; muốn đủ thì sửa bộ thu thập.
- **Người chốt:** Nguyễn Huy.

### D19. Làm lại phần model trong repo này, đánh giá bằng câu trùng thật (10/12/2026)
- **Quyết định:** mở rộng phạm vi của repo sang phần model, thay cho phần "chỉ làm sạch và EDA" của D17. Code ở `src/so_recommender/models/contrastive/`, cấu hình `config/model.toml`, mô tả ở [11_model](11_model.md). Không dùng lại pipeline của Hung (repo `NLightBKA/SER`).
- **Lý do:** khi đọc báo cáo và code của Hung (10/12/2026) thấy các vấn đề làm kết luận "comment có giúp không" chưa đứng được:
  - Đáp án đánh giá do một model teacher tự chấm, và teacher không đọc comment.
  - Chỉ xếp hạng trong vài chục ứng viên cho sẵn, không tìm trên toàn bộ kho.
  - e5 gốc được cho đọc comment, nhưng không có bản e5 gốc không comment để so với `C`.
  - Hàm `clean_text` xóa nhầm chữ dạng `<...>` ở 4.930 câu (1,6%).
  - Comment bị cắt ở 256 token.
  - Train dừng ở khoảng nửa epoch, không có khoảng tin cậy.
- **Cách làm:**
  - **Đáp án là cặp câu trùng do người dùng Stack Overflow đánh dấu:** 76.427 cặp có cả hai câu trong dữ liệu sạch.
  - **Query** là câu bị đóng vì trùng. Câu liên quan là các câu gốc của nó. Tìm trên toàn bộ 310.722 câu.
  - **Câu cách query hoặc câu gốc của nó một liên kết** (câu trùng khác của cùng câu gốc...) bị bỏ khỏi bảng xếp hạng khi chấm, không tính đúng cũng không tính sai.
  - **Chia theo ngày đóng câu:** 80% đóng sớm nhất để train, 10% tiếp theo để val, 10% đóng muộn nhất để test. Không chia theo nhóm câu trùng được, vì một nhóm liên thông chứa 39.637 câu và 42.056 trên 76.427 cặp (55%). Chia theo thời gian cũng giống lúc dùng thật: học từ các lần đóng câu trước, gợi ý cho câu mới.
  - **Bỏ khỏi train mọi cặp có một đầu là query của val hoặc test.**
  - **Comment của câu bị đóng vì trùng chỉ lấy loại viết trước lúc đóng.** Đo ngày 10/12/2026: 50.220 trên 163.854 comment dưới câu trùng (30,6%) viết sau lúc đóng, có câu nói thẳng tới câu gốc ("added answer to dupe", "Details … are in the duplicate"). Câu hỏi mới không có những comment này.
  - **`C` và `C+Cm` có cùng ngân sách chữ:** `C` là tiêu đề + nội dung, cắt ở 376 token. `C+Cm` là đúng chuỗi đó, thêm tối đa 128 token comment. Hai cấu hình chỉ khác nhau ở comment. Thêm hai cấu hình ablation: `C+Cm` bỏ comment `is_low_info`, và `C+Cm` bỏ comment có `[link]`. Lý do cho cấu hình thứ hai: 21% query test có comment đã dán link trước lúc đóng, tức là có người đã tìm hộ câu gốc.
  - **Hệ thống so sánh:** BM25; e5-small-v2 nguyên bản; e5-small-v2 fine-tune trên cặp trùng của tập train (multiple negatives ranking loss, 1 hard negative từ BM25), 3 seed. Bỏ teacher.
  - **Chỉ số:** MRR@10, Recall@1/5/10/20/100, nDCG@10. So `C+Cm` với `C` bằng bootstrap ghép cặp theo query, khoảng tin cậy 95%. Tách riêng các query có comment và các query có câu gốc từng xuất hiện trong train.
- **Hệ quả:**
  - AGENTS.md bỏ quy tắc "không chia tập, không train model".
  - Việc chạy train và encode toàn bộ kho làm trên Google Colab (GPU T4).
  - Nhóm cần thống nhất dùng bộ số nào trong báo cáo cuối, tránh hai bộ số mâu thuẫn.
- **Người chốt:** Nguyễn Huy.

### D20. Đo ảnh hưởng của comment "từ tương lai" ở các câu trong kho (11/12/2026)
- **Quyết định:** giữ nguyên cách chia tập, đáp án và chỉ số của D19. Thêm một phép đánh giá cắt theo thời gian, và khi viết kết luận phải nêu cả số đầy đủ lẫn số đã cắt.
- **Lý do:** đo ngày 11/12/2026, 27,9% comment dưới các câu gốc của tập test được viết sau khi query được đăng. D19 chỉ lọc comment theo thời gian ở phía query.
- **Cách làm:**
  - Thêm văn bản `cm_docsnap`: như `cm`, nhưng chỉ giữ comment viết trước ngày bắt đầu tập test (06/07/2023). Cấu hình `cm_snap` (query `cm`) và `cmd_snap` (query `c`) dùng văn bản này cho kho.
  - Chấm thêm trên nhóm query đăng sau ngày đó (3.696 trên 6.816). Với nhóm này, kho không có comment nào viết sau query.
  - Ablation và các cấu hình một seed được so ghép cặp với `c` **cùng seed**.
- **Kết quả (MRR@10, `cm` trừ `c`, 3 seed):** toàn bộ query +0,028; query sau 06/07/2023 +0,023; thêm cắt comment của kho +0,019; thêm query không comment +0,010. Cả bốn đều có khoảng tin cậy 95% nằm trên 0.
- **Giới hạn:** chỉ cắt lúc đánh giá, lúc train model vẫn đọc mọi comment.
- **Hệ quả:** train seed 42, 87 và hai ablation chạy trên máy cá nhân (RTX 4050) thay vì Colab, vì Colab hết hạn mức GPU.
- **Người chốt:** Nguyễn Huy.

### D21. EDA phân tích thêm cặp câu trùng (23/12/2026)
- **Quyết định:** EDA có thêm phần cặp câu trùng → câu gốc (hình 15–17, mục `duplicate_pairs` trong `reports/eda/summary.json`). Thay cho phần "EDA không phân tích theo câu gốc" suy ra từ D17. Pipeline làm sạch không đổi, data contract không đổi.
- **Lý do:** cặp trùng là nhãn để train và chấm model (D19), nên báo cáo cần cho thấy nhãn này trông thế nào.
- **Cách làm:** `so_recommender.eda.pairs` đọc `data/clean/duplicate_pairs.parquet` (sinh bởi `scripts/duplicate_pairs.py`), chỉ giữ cặp có cả hai câu trong dữ liệu sạch. Số từ chung của tiêu đề được so với cặp không liên quan, tạo bằng cách xáo trộn câu gốc.
- **Người chốt:** Nguyễn Huy.

### D22. Thêm thí nghiệm về loss, encoder và phân tích lỗi (23/12/2026)
- **Quyết định:** chạy thêm, chỉ để so sánh, không thay model chính của D19:
  - Ablation loss trên cấu hình `c`, seed 13: bỏ hard negative (`e5_ft_nohn`), τ = 10 và τ = 50 (`e5_ft_tau10`, `e5_ft_tau50`). Sau đó train thêm `cm` với τ = 50 để so với `c` ở cùng τ.
  - Encoder khác chưa fine-tune: `BAAI/bge-small-en-v1.5` (`bge_zero`), `intfloat/e5-base-v2` (`e5base_zero`), với `c` và `cm`.
  - Fine-tune bge-small với `c` và `cm`, seed 13 (`bge_ft`), để xem mức lợi của comment có lặp lại ở encoder khác không.
  - Đường cong học từ nhật ký train, và phân tích lỗi trên 100 query tìm sai.
- **Lý do:** môn Deep Learning cần biết từng thành phần đóng góp bao nhiêu và vì sao chọn encoder này. Trước đó báo cáo mới có một encoder và một cấu hình loss.
- **Cách làm:** mỗi thí nghiệm là một mục `[experiments.<tên>]` trong `config/model.toml`, chỉ ghi đè khóa cần đổi. Chạy bằng `scripts/model_experiments.py`. Chia tập, đáp án và cách chấm giữ nguyên. Bỏ hard negative vẫn dùng đúng 58.049 cặp train cũ. Nếu phải chọn cấu hình thì chọn theo tập val, tập test chỉ để báo cáo.
- **Giới hạn:** mỗi thí nghiệm một seed (τ = 50 sau đó chạy đủ ba seed, xem phần kết quả bổ sung). Ba seed của model chính lệch nhau tới 0,006 MRR@10, nên chênh lệch cỡ đó chưa kết luận được.
- **Kết quả (seed 13):** comment giúp ích cả khi fine-tune bge-small. Bỏ hard negative thì điểm chung giảm nhưng nhóm câu gốc chưa gặp tăng. τ = 50 tốt hơn τ = 20 trên cả val và test, và ở τ = 50 comment vẫn giúp ích (0,177 → 0,207, +0,030). Bản chính giữ τ = 20 vì τ = 50 mới có một seed. Bảng số ở [11_model.md](11_model.md).
- **Bổ sung (23/12/2026, ghi trước khi có kết quả):** chạy thêm seed 42 và 87 ở τ = 50 cho `c` và `cm`. So `cm` với `c` trên điểm trung bình 3 seed, giống bản chính. Riêng nhóm câu gốc chưa gặp, tính thêm trên val và test gộp lại (2.434 query), vì mỗi tập quá ít câu. Cách gộp này nghĩ ra sau khi đã thấy kết quả một seed, nên báo cáo phải ghi là phân tích thêm.
- **Kết quả bổ sung (24/12/2026, ba seed):** ở τ = 50, `c` đạt 0,170 và `cm` đạt 0,207 trên test, tức +0,037 [+0,031, +0,043]; trên val +0,028 [+0,023, +0,034]. Với câu gốc chưa gặp: test +0,018 [+0,006, +0,031], val +0,011 [−0,003, +0,024], gộp hai tập +0,015 [+0,006, +0,025]. Seed 87 của `c` thấp hơn hai seed kia 0,020, nên mức tăng một seed dao động từ +0,029 đến +0,051. Bản chính vẫn là τ = 20; có đổi sang τ = 50 hay không thì nhóm chưa quyết định.
- **Người chốt:** Nguyễn Huy.

## Câu hỏi mở

| # | Câu hỏi | Ai chốt | Trạng thái |
|---|---|---|---|
| Q1 | Báo TA việc đổi nguồn sang Stack Overflow, Stack Overflow có tính là "social media" không | ? | Chưa hỏi lại |
| Q2 | Lưu trữ: Python + Parquet/SQL, hay lakehouse/Spark | Nguyễn Huy | Đang cân nhắc. Đề xuất ban đầu là Python ([06](06_architecture.md#lưu-trữ)). Ngày 29/10 Nguyễn Huy nghiêng về Spark: lấy hết dữ liệu rồi dùng Spark làm sạch, đến lúc train mà nhiều quá thì cắt bớt. Bước làm sạch hiện chạy bằng PySpark |
| Q3 | Phạm vi tag: `python`, hay thêm `pandas`, hay tag khác | ETL | Chỉ `python`. 10 trang seed (24/10), rồi tăng lên 100 trang (25/10, D10), rồi 200 trang (29/10, D14), rồi 300 trang (16/11, D16). Muốn thêm tag thì thêm vào `config/collect.toml`, lịch hằng ngày sẽ lấy tiếp |
| Q4 | Data contract lên 1.0 | ETL + Hung | Hung đã gửi định dạng (D9). Còn chờ Hung trả lời các trường bổ sung và cách lưu nhãn ([04](04_data_contract.md#câu-hỏi-mở-cần-chốt-với-bên-model)) |
| Q5 | Ai làm phần "Training + viết báo cáo" | Nam, Hoàng | Chưa chọn |
| Q8 | Giữ `documents.json`, `documents.parquet`, hay cả hai | Nhóm | Đang xuất song song (D17) |
