# EDA: dữ liệu Stack Overflow sau khi làm sạch

Phân tích khám phá trên các bảng trong `data/clean/` (kết quả của pipeline Spark). Bố cục bám theo bài giảng **L4 Exploratory data analysis**: xét từng biến một (thống kê tóm tắt, histogram, box plot, bar chart, run sequence), sau đó xét quan hệ giữa các biến (scatter plot, scatterplot matrix, tương quan), cuối cùng là tìm cấu trúc trong dữ liệu (SVD, k-means). Phần B là bằng chứng cho các quyết định làm sạch.

Chạy lại (khoảng 1 phút với bản 300 trang seed):

```bash
uv run --group eda python scripts/link_leak.py          # cần data/raw
uv run --group eda python scripts/duplicate_pairs.py    # cần data/raw, cho hình 15–17
uv run --group eda python -m so_recommender.eda
```

Số liệu đầy đủ nằm trong `summary.json` và `tables.md`, hình nằm trong `figures/`. Mọi con số dưới đây lấy từ lần chạy ngày **21/11/2026** trên bản dữ liệu **300 trang seed** (zip ngày 19/11/2026, 311.963 câu hỏi thô). Bản trước (100 trang seed, 93.399 câu sạch) nằm trong lịch sử git.

Bước làm sạch không tạo cặp trùng và không chia train/val/test ([D17](../../docs/decisions.md)). Phần cặp câu trùng (hình 15–17, thêm ngày 23/12/2026, [D21](../../docs/decisions.md)) đọc `data/clean/duplicate_pairs.parquet`; thiếu file này thì EDA bỏ qua ba hình đó.

## Cách chọn biểu đồ

Bài giảng **L5–6 Data visualization** dạy chọn biểu đồ theo câu hỏi muốn trả lời, không theo tên biểu đồ. Mỗi hình trong báo cáo này được chọn theo hai bước:

1. **Xác định loại dữ liệu:** phân loại (tag, vai trò), số liên tục (điểm, lượt xem, độ dài), hoặc thời gian.
2. **Chọn theo điều muốn thấy:**

| Câu hỏi | Dữ liệu | Biểu đồ | Hình |
|---|---|---|---|
| Mỗi nhóm có bao nhiêu, nhóm nào nhiều nhất? (xếp hạng) | Một biến phân loại và số đếm | Bar ngang, xếp từ lớn đến nhỏ | 2, 10, 12 |
| Mỗi nhóm lại chia thành gì? (một tổng chia thành các phần) | Hai biến phân loại | Stacked bar | 11, 13 |
| Số liệu thay đổi thế nào theo thời gian? | Một số theo từng tháng | Line | 1 |
| Một biến số trải ra thế nào? (phân phối) | Một biến số liên tục | Histogram; thang log vì dữ liệu lệch phải | 3, 17 |
| Hai tỉ lệ khác nhau thế nào ở từng nhóm? (so sánh) | Hai dãy phần trăm trên cùng các nhóm | Bar ghép đôi | 15, 16 |
| Các nhóm khác nhau thế nào trên một biến? (phân phối theo nhóm) | Biến số chia theo nhóm | Box plot | 4 |
| Hai biến số có liên quan không? (quan hệ) | Hai biến số liên tục | Scatter | 5 |
| Nhiều biến số, cặp nào liên quan? (quan hệ) | Nhiều biến số | Scatterplot matrix, heatmap tương quan | 6, 7 |
| Hai nhóm khác nhau thế nào trên nhiều biến cùng lúc? (nhiều biến) | Nhiều biến số, chia theo nhóm | Parallel coordinates (đường trung vị, dải Q1–Q3) | 14 |
| Văn bản chia thành nhóm nào? (cấu trúc) | TF-IDF của văn bản | Scatter sau SVD, đường khuỷu k-means | 8, 9 |

**Phân biệt các cặp dễ nhầm:**
- **Bar và histogram.** Bar có trục x là các nhóm rời nhau (tag này, tag kia), xếp lại thứ tự không đổi nghĩa. Histogram có trục x là một dải số liên tục bị cắt thành khoảng.
- **Histogram và box plot.** Cả hai cho thấy phân phối. Histogram cho thấy hình dạng chi tiết nhưng chỉ so được vài nhóm. Box plot gọn, so được nhiều nhóm cạnh nhau, nhưng ẩn hình dạng.
- **Scatter và heatmap.** Scatter mỗi chấm là một câu hỏi, xem được từng cặp biến. Heatmap mỗi ô là một con số tóm tắt (hệ số tương quan), xem được nhiều cặp cùng lúc nhưng mất chi tiết.
- **Line và bar.** Line cho dữ liệu có thứ tự liên tục như thời gian. Bar cho các hạng mục rời nhau.

**Lưu ý khi chọn tham số.** Số bin của histogram ảnh hưởng đến kết luận, nên các biến lệch phải (độ dài body, độ dài comment) được chia bin theo thang log. Điểm (`score`) có cột nhọn tại 0 nên không dùng violin cho biến này.

## 1. Dữ liệu và kiểu biến

| Bảng | Số dòng |
|---|---:|
| Câu hỏi | 310.722 |
| Câu trả lời | 661.846 |
| Comment | 1.714.387 (777.323 dưới câu hỏi, còn lại dưới câu trả lời) |

Câu hỏi được đăng từ 02/08/2008 đến 14/11/2026.

| Biến | Kiểu |
|---|---|
| `title`, `body_text`, `body_code`, comment | Văn bản |
| `tags` | Phân loại, nhiều giá trị trên một câu |
| `closed_reason`, `is_closed_duplicate` | Phân loại |
| `score`, `view_count`, `answer_count`, `comment_count` | Số, rời rạc (`score` có thể âm) |
| `creation_date` | Thời gian |
| Vai trò: câu bị đóng vì trùng / câu khác | Phân loại, suy ra từ `is_closed_duplicate` |

**Vai trò** của một câu hỏi:
- **Câu bị đóng vì trùng:** `closed_reason` là `Duplicate` hoặc `exact duplicate` (tên cũ của cùng lý do, trước khoảng 2013). Có 68.265 câu (22,0%), trong đó 1.704 câu `exact duplicate`.
- **Câu khác:** còn lại, kể cả các câu được câu khác trỏ tới. Có 242.457 câu.

**Mẫu không ngẫu nhiên.** Câu hỏi vào tập dữ liệu qua seed vote cao nhất của tag `python` và các câu liên kết tới chúng ([03](../../docs/03_data_source.md)). Các tỉ lệ dưới đây mô tả tập này, không mô tả toàn bộ Stack Overflow.

## 2. Từng biến một

### Thống kê tóm tắt của câu hỏi

| Biến | Mean | Median | Mode | Std | Skewness | Kurtosis |
|---|---:|---:|---:|---:|---:|---:|
| `score` | 14,9 | 1 | 0 | 124,3 | 64,7 | 9.501 |
| `view_count` | 21.297 | 833 | 1 | 131.218 | 23,1 | 855 |
| `answer_count` | 2,13 | 1 | 1 | 2,97 | 11,1 | 558 |
| `comment_count` | 2,50 | 2 | 0 | 2,83 | 2,2 | 9,4 |
| Độ dài tiêu đề (ký tự) | 56,1 | 53 | 45 | 21,3 | 1,04 | 1,6 |
| Độ dài body (từ, không tính code) | 93,3 | 75 | 56 | 73,9 | 5,4 | 131 |
| Số khối code | 1,71 | 1 | 1 | 1,43 | 1,8 | 9,7 |
| Số tag | 2,99 | 3 | 3 | 1,19 | 0,12 | −0,87 |

Thêm: câu trả lời có trung vị 41 từ, mode bằng 0 vì có câu trả lời chỉ gồm code. Comment có trung vị 21 từ. 25,7% câu trả lời được chấp nhận.

**Nhận xét:**
- `score` và `view_count` **lệch phải rất mạnh** (skewness 65 và 23). Mean gấp hàng chục lần median vì có vài câu kinh điển với hàng triệu lượt xem (lớn nhất 9.015.670). Theo slide L4, với phân phối lệch như vậy thì **dùng median, không dùng mean**, và vẽ trên thang log.
- Bản 300 trang có mean điểm thấp hơn hẳn bản 100 trang (14,9 so với 34,7) dù median vẫn là 1: phần lớn câu thêm vào là câu liên kết ít nổi tiếng hơn seed. Đây là ảnh hưởng của cách lấy mẫu, không phải thay đổi của Stack Overflow.
- Độ dài tiêu đề và số tag gần đối xứng. Số tag có mean, median, mode đều xấp xỉ 3 và kurtosis âm vì bị chặn ở 1–5 tag.
- Số comment có mode bằng 0: 85.245 câu hỏi (27,4%) không có comment nào (hình 3).
- 1.288 câu có đúng 1 lượt xem (cụm sát mép trái hình 5). Chưa rõ nguyên nhân, chưa dùng chúng làm ví dụ.

### Hình

- **Hình 1** `fig01_questions_per_month.png` (run sequence plot). Số câu hỏi tăng đều tới đỉnh tháng 05/2020 (3.699 câu), giảm dần đến 2022 rồi giảm mạnh từ năm 2023. Tỉ lệ câu bị đóng vì trùng tăng theo năm (7,6% năm 2008, 13,8% năm 2012, 36,9% năm 2025). Có thể một phần do cách thu thập (câu mới chỉ vào tập khi liên kết tới seed), chưa kiểm chứng.
- **Hình 2** `fig02_top_tags.png`. `python` có mặt ở 269.915 câu hỏi (86,9%). Tiếp theo là `python-3.x` (43.597), `pandas` (39.018), `django` (16.128), `list` (14.346), `dataframe` (14.226), `numpy` (14.084), `python-2.7` (12.622). Sau khi đổi tag đồng nghĩa còn 13.358 tag khác nhau; 35,4% trong số đó chỉ xuất hiện ở một câu.
- **Hình 3** `fig03_histograms.png`. Độ dài body và độ dài comment có dạng gần chuông **trên thang log** (gần log-normal). Số comment trên mỗi câu hỏi giảm dần từ 0.

### Theo vai trò (box plot, hình 4 `fig04_boxplots_by_role.png`)

| | Câu bị đóng vì trùng | Câu khác |
|---|---:|---:|
| Không có comment | 23,9% | 28,4% |
| Không có câu trả lời | 25,4% | 9,6% |
| Có khối code | 86,0% | 82,3% |
| Trung vị số comment | 2 | 2 |
| Trung vị độ dài body (từ) | 61 | 80 |

**Nhận xét:**
- **Khoảng 1/4 câu hỏi không có comment** ở cả hai nhóm. Với những câu này, cấu hình `C+Cm` không khác gì `C`. Khi đánh giá nên tách riêng nhóm câu có comment.
- Câu bị đóng vì trùng ngắn hơn câu khác (61 so với 80 từ) và một phần tư không có câu trả lời. Khả năng cao là vì chúng bị đóng trước khi ai kịp trả lời.

**Nhiều biến cùng lúc (parallel coordinates, hình 14 `fig14_parallel_coordinates.png`).** Mỗi nhóm là một đường nối trung vị của sáu biến, dải mờ là khoảng Q1 đến Q3. Mỗi trục là thứ hạng phần trăm của giá trị trong toàn bộ câu hỏi, nên các biến khác đơn vị vẽ chung được; số dưới tên biến là trung vị gốc. Không vẽ từng câu một vì hàng trăm nghìn đường chồng thành một mảng đặc.
- Câu bị đóng vì trùng nằm thấp hơn câu khác ở lượt xem (trung vị 231 so với 1.089), điểm và độ dài body. Số câu trả lời có cùng trung vị (1) nhưng Q1 khác (0 so với 1).
- Số comment và số tag không phân biệt được hai nhóm (cùng trung vị 2 và 3). Khớp với hình 7: comment là tín hiệu riêng, không đi theo độ nổi tiếng.
- Điểm có trung vị 0 và 1 nên chỉ thấy khác ở Q3 (1 so với 4); phần đuôi xem ở hình 4.

## 3. Quan hệ giữa các biến

- **Hình 5** `fig05_score_vs_views.png` (scatter, 20.000 câu ngẫu nhiên). Điểm và lượt xem tăng cùng nhau trên thang log-log; hệ số Spearman tính trên toàn bộ 310.722 câu là ρ = 0,68. Câu bị đóng vì trùng (cam) nằm ở vùng ít lượt xem, điểm quanh 0.
- **Hình 6** `fig06_scatter_matrix.png` (scatterplot matrix, 3.000 câu, thang log1p).
- **Hình 7** `fig07_correlation.png` (tương quan Spearman):
  - Ba biến `score`, `view_count`, `answer_count` tương quan với nhau (ρ = 0,68; 0,43; 0,53), yếu hơn bản 100 trang (0,75; 0,57; 0,66).
  - `comment_count` gần như **không tương quan** với biến nào (|ρ| ≤ 0,11). Số comment không phải là thước đo độ nổi tiếng mà là một tín hiệu riêng, nên đáng thử trong cấu hình `C+Cm`. Hình không cho biết nội dung comment có giúp gợi ý đúng hơn hay không.

## 3b. Cặp câu trùng

76.406 cặp có cả hai câu trong dữ liệu sạch, nối 68.151 câu trùng với 18.919 câu gốc (trung bình 1,12 câu gốc cho một câu trùng).

- **Hình 15** `fig15_duplicates_per_original.png`. 58,7% câu gốc chỉ có một câu trùng, nhưng 6,4% câu gốc có từ 10 câu trùng trở lên giữ 55,6% số cặp. 100 câu gốc lớn nhất giữ 25,2%. Lớn nhất là câu về `IndentationError` (877 câu trùng). Model train trên các cặp này sẽ gặp câu gốc phổ biến rất nhiều lần, nên kết quả phải tách câu gốc đã gặp và chưa gặp.
- **Hình 16** `fig16_title_overlap.png`. 34,6% cặp trùng không chung từ nào trong tiêu đề, 36,2% chung đúng một từ (không tính từ phổ biến và `python`). Ở cặp không liên quan, 92,8% không chung từ nào. Từ chung là tín hiệu có ích, nhưng một phần ba số cặp không có tín hiệu này ở tiêu đề. Hình chỉ xét tiêu đề, chưa xét nội dung.
- **Hình 17** `fig17_duplicate_gap.png`. Câu trùng được đăng sau câu gốc với trung vị 6,1 năm; 60,4% số cặp cách nhau trên 5 năm. 3,5% cặp có câu gốc mới hơn câu trùng. Câu mới thường trỏ về câu cũ, khớp với cách chia tập theo thời gian.
- Chỉ 53,3% số cặp có chung một tag ngoài `python`, nên lọc theo tag sẽ bỏ sót gần một nửa.

Số câu trùng của mỗi câu gốc chỉ tính trong dữ liệu đã thu thập, bắt đầu từ các câu vote cao, nên có thể nghiêng về câu nổi tiếng.

## 4. Cấu trúc trong văn bản (SVD và k-means)

- **Hình 8** `fig08_svd_by_tag.png`. TF-IDF của 20.000 câu hỏi ngẫu nhiên (13.540 từ), chiếu xuống 2 chiều bằng SVD. Hai chiều chỉ giữ 1,0% phương sai (100 chiều giữ 18,1%), nên hình chỉ cho thấy xu hướng: câu `pandas` (xanh) tách lên phía trên, câu `django` (cam) nằm phía dưới, `numpy` (xanh lá) chồng lên vùng giữa. Chủ đề thư viện là trục khác biệt rõ nhất.
- **Hình 9** `fig09_kmeans_elbow.png`. Inertia của k-means giảm đều từ k = 2 đến 12 (mỗi cụm thêm vào giảm 0,7% đến 2,3%), **không có khuỷu rõ**. Văn bản không tách thành vài cụm gọn. Chọn k = 8 để mô tả:

| Cụm | Số câu | Từ đặc trưng | Chủ đề |
|---:|---:|---|---|
| 3 | 6.670 | function, code, class, use | Câu hỏi Python chung |
| 2 | 2.977 | error, django, flask, page, selenium | Web, tự động hóa trình duyệt |
| 1 | 2.835 | file, files, py, script, directory, csv | File, chạy script |
| 6 | 2.213 | dataframe, column, pandas, rows | pandas |
| 7 | 2.030 | list, lists, elements, dictionary | List, dict |
| 5 | 1.284 | install, pip, version, package, module | Cài đặt |
| 0 | 1.254 | string, strings, convert, characters | Chuỗi |
| 4 | 737 | plot, matplotlib, axis, graph | Vẽ đồ thị |

Số hiệu cụm do k-means đặt và thay đổi giữa các lần chạy; so sánh theo từ đặc trưng, không theo số hiệu.

## B. Bằng chứng cho các quyết định làm sạch

Bảng chi tiết trong `tables.md` (sinh tự động từ `reports/cleaning_stats.json`).

- **Số dòng qua từng bước (hình 10 `fig10_cleaning_removed.png`).** Bước khử trùng bản ghi loại nhiều nhất: 641.027 dòng câu hỏi thô chỉ còn 311.963 câu (51,3% là bản lặp, chủ yếu do lỗi lặp trang của `linked` trước 14/11). Lọc chất lượng loại 1.240 câu (1.208 vì `score <= -5`, 32 bản sao y hệt). Lọc comment lộ đáp án loại 46.717 comment (2,6%).
- **Ngưỡng điểm (hình 11 `fig11_score_profile.png`).** Tỉ lệ câu bị đóng vì lý do khác tăng đều khi điểm giảm (1,1% ở nhóm ≥ 0; 14,4% ở −4; 18,7% ở −5; 26,0% ở ≤ −7), không có điểm gãy tự nhiên. Ngưỡng −5 là lựa chọn có chủ đích (D18), giữ nguyên sau khi kiểm tra lại trên bản 300 trang.
- **Comment lộ đáp án (hình 12 `fig12_leaky_patterns.png`).** Mẫu "duplicate of", "possible duplicate" và "does this answer your question" chiếm gần hết; một comment có thể khớp nhiều mẫu. Sau khi lọc, vẫn còn 7.027 trên 68.265 câu bị đóng vì trùng (10,3%) có comment dẫn link tới đúng câu gốc; link này đã được thay bằng `[link]`.
- **Comment ít thông tin (hình 13 `fig13_low_info.png`).** 39.601 comment (2,3%) được gắn cờ `is_low_info`: 3,8% comment dưới câu hỏi và 1,1% dưới câu trả lời. Chỉ gắn cờ, không loại.

## 5. Hệ quả cho các bước tiếp theo

1. **Dùng median và thang log** cho `score`, `view_count`, độ dài. Không dùng mean để mô tả các biến này.
2. **Báo cáo kết quả riêng cho câu có comment.** 27,4% câu hỏi không có comment nên `C+Cm` không khác `C` ở các câu này.
3. **Văn bản chia theo chủ đề thư viện** (pandas, Django, matplotlib…). Kết quả nên tách theo cặp cùng thư viện và khác thư viện, vì cặp khác thư viện dễ phân biệt hơn.
4. **Tag làm nhãn cần xử lý tag phổ biến và tag hiếm.** `python` có ở 86,9% câu; 35,4% tag chỉ xuất hiện ở một câu nên không bao giờ khớp được với câu khác.
5. **Kết luận chỉ nói cho tập này.** Mẫu lấy qua seed vote cao và câu liên kết, nghiêng về 2016–2022.
