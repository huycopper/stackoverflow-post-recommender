# Phần model: khác gì bản của Hung và các phát hiện mới

Ngày 11/12/2026. Bản của Hung là repo `NLightBKA/SER` và `SER_FINAL_REPORT.docx`, đọc ngày 10/12/2026. Nếu Hung đã sửa sau ngày đó thì cần đối chiếu lại.

## 1. Tóm tắt

1. **Kết luận đổi chiều:** bản của Hung nói comment không giúp. Đánh giá bằng câu trùng thật thì comment **có giúp**, sau khi fine-tune: MRR@10 từ 0,156 lên 0,184 (3 seed).
2. **Con số này còn lạc quan.** Khi bỏ comment viết sau thời điểm hỏi, mức tăng còn +0,019. Nếu câu hỏi đầu vào là câu vừa đăng, chưa có comment, mức tăng còn +0,010. Cả hai vẫn có ý nghĩa thống kê.
3. **Phần lớn lợi ích đến từ comment ở các bài trong kho**, không phải ở câu hỏi đầu vào.
4. **Fine-tune không giúp với câu gốc chưa từng gặp khi train.** Đây là giới hạn lớn nhất của model hiện tại.
5. **Hai bộ số gốc của hai bản không so trực tiếp được**, vì đáp án và cách chấm khác nhau. Vì vậy model của Hung đã được chạy lại trên chính tập test của bản này (mục 3.1). Trên cùng đề, bản này hơn rõ: MRR@10 0,184 so với 0,110 (có comment) và 0,156 so với 0,103 (không comment).
6. **Với câu hỏi bình thường thì ngược lại** (mục 3.2): khi tìm câu liên quan mà người hỏi tự link tới, model của Hung tốt hơn (MRR@10 0,204 so với 0,172). Hướng 2 gần như không hơn e5 gốc với câu hỏi mới. Hai hướng mạnh ở hai việc khác nhau.

## 2. Khác nhau giữa hai bản

### 2.1 Bảng so sánh

| | Bản của Hung | Bản này |
|---|---|---|
| Đáp án đúng là gì | Điểm cosine của một model teacher (`bge-base-en-v1.5`), ngưỡng ≥ 0,8 | Câu gốc mà người dùng Stack Overflow đánh dấu khi đóng câu trùng |
| Đáp án có đọc comment không | Không, teacher chỉ đọc tiêu đề và nội dung | Không phụ thuộc văn bản |
| Tìm trong đâu | Vài chục ứng viên đã chọn sẵn cho mỗi query | Toàn bộ 310.722 câu |
| Chia train/test | Ngẫu nhiên theo bài, 90/10 | Theo ngày đóng câu, 80/10/10 |
| Số query test | 31.072 (17.828 có ít nhất một ứng viên liên quan) | 6.816 |
| Model | `multilingual-e5-small` | `e5-small-v2` |
| Cách train | Bắt chước điểm teacher (CosineSimilarityLoss trên thứ hạng) | Kéo câu trùng lại gần câu gốc (multiple negatives ranking loss, 1 hard negative BM25) |
| Độ dài train | Dừng tay ở khoảng nửa epoch | 2 epoch, chọn checkpoint tốt nhất trên val |
| Giới hạn đầu vào | 256 token cho cả bài và comment | Bài tối đa 376 token, thêm tối đa 128 token comment |
| Lọc comment theo thời gian | Không | Có (mục 4.4) |
| Baseline | Random, BM25 (không comment), e5 gốc (chỉ bản có comment) | BM25 và e5 gốc, cả hai cấu hình |
| Seed, khoảng tin cậy | 1 seed, không có | 3 seed, bootstrap ghép cặp 95% |
| Ablation | Không | Bỏ comment ít thông tin, bỏ comment có link, comment một phía, cắt comment theo thời gian |

### 2.2 Vì sao các khác biệt này quan trọng

- **Đáp án từ teacher không đọc comment.** Model có comment càng dùng comment thì càng lệch khỏi teacher, nên bị chấm thấp. Thiết kế này không trả lời được "comment có giúp không". Báo cáo của Hung cũng tự ghi nhận giới hạn này (mục 1.3 và 5.4.1).
- **Chỉ xếp hạng trong ứng viên có sẵn** làm điểm cao hơn nhiều so với tìm thật. Chính báo cáo đó cho thấy xếp ngẫu nhiên đã đạt NDCG@1 = 0,762.
- **256 token cho cả bài và comment.** Comment nằm cuối nên bị cắt trước. Với bài dài, bản C+Cm gần như không khác bản C.
- **Hàm `clean_text`** xóa mọi đoạn dạng `<...>` trước khi giải mã HTML, làm mất chữ ở 4.930 câu (1,6%). Phần làm sạch dữ liệu của nhóm (`data/clean`) không bị lỗi này.
- **e5 gốc chỉ chạy bản có comment**, nên không tách được tác dụng của comment khỏi tác dụng của fine-tune.

### 2.3 Hai bộ số gốc không so được

Hung báo Precision@1 = 0,449. Bản này có Recall@1 = 0,108. Điều đó **không** nghĩa là model này kém hơn: một bên chọn trong vài chục ứng viên theo đáp án của teacher, bên kia chọn trong 310 nghìn câu theo đáp án của người dùng. Để so được, model của Hung được chấm lại trên cùng đề với bản này (mục 3.1).

### 2.4 Những gì bản của Hung có mà bản này không làm

- Chưng cất từ model lớn sang model nhỏ (teacher và student).
- Thiết kế hệ thống phục vụ (FAISS) và đo tốc độ encode.
- Dùng model đa ngôn ngữ.

## 3. Kết quả chính (tập test, 6.816 query)

| Model | Cấu hình | Số lần chạy | MRR@10 | Recall@1 | Recall@10 | Recall@100 |
|---|---|---|---|---|---|---|
| BM25 | C | 1 | 0,052 | 0,027 | 0,107 | 0,255 |
| BM25 | C+Cm | 1 | 0,052 | 0,026 | 0,112 | 0,264 |
| e5 gốc | C | 1 | 0,087 | 0,047 | 0,168 | 0,350 |
| e5 gốc | C+Cm | 1 | 0,086 | 0,045 | 0,176 | 0,372 |
| e5 fine-tune | C | 3 | 0,156 | 0,085 | 0,307 | 0,550 |
| **e5 fine-tune** | **C+Cm** | 3 | **0,184** | **0,108** | **0,339** | **0,605** |

C+Cm so với C ở model fine-tune, trên toàn bộ query: MRR@10 **+0,028** [+0,023, +0,034], Recall@10 +0,032 [+0,024, +0,040], p < 0,001.

Từng seed (MRR@10, C → C+Cm):

| Seed | Chạy ở | C | C+Cm |
|---|---|---|---|
| 13 | Colab (T4) | 0,156 | 0,183 |
| 42 | Máy cá nhân (RTX 4050) | 0,159 | 0,183 |
| 87 | Máy cá nhân | 0,153 | 0,188 |

### 3.1 Hai hướng trên cùng một đề

Ngày 16/12/2026, model cuối của Hung được tải từ Drive của Hung: `attempt_02` (không comment) và `attempt_01` (có comment). Hai model được chạy trên đúng đề của bản này: 6.816 query test, tìm trong toàn bộ 310.722 câu, đáp án là câu gốc do người dùng đánh dấu.

Mỗi model đọc văn bản đúng như lúc Hung train, theo `src/common/text.py` của repo Hung:

- tiêu đề + ". " + nội dung (không có code), rồi đến comment;
- xóa thẻ `<...>`, giữ cả lỗi của hàm `clean_text` (mục 2.2);
- cắt ở 256 từ rồi 256 token, thêm tiền tố "query: ".

Văn bản lấy từ `data/clean/documents.parquet`. File này có SHA-256 trùng với file Hung dùng (ghi trong `shuffle_order.json`), nên hai bên dùng cùng dữ liệu.

| Model | Cấu hình | MRR@10 | Recall@1 | Recall@10 | Recall@100 |
|---|---|---|---|---|---|
| BM25 | C | 0,052 | 0,027 | 0,107 | 0,255 |
| e5 gốc (`e5-small-v2`) | C | 0,087 | 0,047 | 0,168 | 0,350 |
| Hướng 1 (Hung) | C | 0,103 | 0,057 | 0,202 | 0,397 |
| Hướng 1 (Hung) | C+Cm | 0,110 | 0,062 | 0,215 | 0,406 |
| Hướng 2 (bản này, 3 seed) | C | 0,156 | 0,085 | 0,307 | 0,550 |
| **Hướng 2 (bản này, 3 seed)** | **C+Cm** | **0,184** | **0,108** | **0,339** | **0,605** |

Chênh lệch giữa Hướng 2 và Hướng 1 (bootstrap ghép cặp, KTC 95%, p < 0,001 ở mọi dòng):

| So sánh | MRR@10 | Recall@10 |
|---|---|---|
| C | +0,054 [+0,047, +0,060] | +0,105 [+0,094, +0,116] |
| C+Cm | +0,074 [+0,067, +0,082] | +0,124 [+0,113, +0,135] |

- **Hướng 2 tốt hơn rõ trên bài toán tìm câu gốc.** Với C+Cm, MRR@10 cao hơn khoảng 67%, và Recall@100 cao hơn khoảng 20 điểm phần trăm.
- **Model của Hung vẫn hơn e5 gốc và BM25.** Chưng cất từ teacher có giúp, dù model chưa từng thấy nhãn trùng.
- **Ở model của Hung, comment cũng giúp một chút:** từ 0,103 lên 0,110 MRR@10. Kết quả này khớp với mục 4.1, khác với kết luận "comment không giúp" trong báo cáo của Hung.
- **Comment viết sau khi đóng câu hầu như không ảnh hưởng.** Hung đưa mọi comment vào. Nếu chỉ giữ các comment mà bản này giữ (viết trước khi đóng), MRR@10 vẫn là 0,110, dù văn bản khác ở 20.961 câu. Lý do: với giới hạn 256 từ, comment nằm cuối nên phần lớn đã bị cắt.

**Kiểm tra trùng với phần train của Hung.** Hung chia ngẫu nhiên theo bài (seed 42, 10% cuối của thứ tự xáo trộn là test). Theo `shuffle_order.json` của Hung:

- 6.129/6.816 query test của bản này (90%) nằm trong phần train của Hung;
- 5.618 query có cả câu hỏi và câu gốc đều nằm trong phần train đó.

Model của Hung không học từ nhãn trùng, nhưng đã đọc văn bản của các bài này khi train. Vì vậy cần tách riêng 687 query nằm trong phần test của Hung:

| Nhóm | Số query | BM25 C | Hướng 1 C | Hướng 1 C+Cm | Hướng 2 C | Hướng 2 C+Cm |
|---|---|---|---|---|---|---|
| Query trong phần test của Hung | 687 | 0,039 | 0,087 | 0,102 | 0,137 | 0,174 |
| Query và câu gốc trong phần train của Hung | 5.618 | 0,053 | 0,105 | 0,112 | 0,159 | 0,187 |

Nhóm 687 query khó hơn với **mọi** hệ thống, kể cả BM25 (không train gì). Khoảng cách giữa hai hướng ở nhóm này vẫn giữ nguyên: C+Cm +0,072 [+0,050, +0,095], C +0,050 [+0,032, +0,068]. Việc trùng với phần train của Hung không làm thay đổi kết luận.

**Lưu ý khi trình bày:**

- Đề này là đề của Hướng 2, và Hướng 2 được train đúng cho đề này (nhãn trùng thật, chia theo thời gian). Hướng 1 được train để bắt chước teacher. Kết quả trên trả lời "hướng nào tìm câu gốc tốt hơn". Nó không đánh giá chất lượng chưng cất.
- Hai hướng dùng hai model gốc khác nhau (`multilingual-e5-small` và `e5-small-v2`). Chưa chạy `multilingual-e5-small` gốc trên đề này, nên chưa tách được phần chênh nào do model gốc, phần nào do cách train.
- Hướng 1 chỉ có 1 lần chạy, Hướng 2 là trung bình 3 seed.

### 3.2 Đề thứ hai: câu hỏi bình thường tìm câu liên quan

Đề ở mục 3.1 chỉ gồm câu bị đóng vì trùng. Nó không cho biết model làm gì với một câu hỏi bình thường. Đề thứ hai lấp chỗ này.

**Cách dựng đề (17/12/2026):**

- **Câu hỏi:** câu **không** bị đóng vì trùng, mà người hỏi tự dán link tới câu Stack Overflow khác trong bài (ví dụ "tôi đã đọc bài này nhưng chưa giải quyết được").
- **Đáp án:** các câu được link tới, có trong kho.
- **Loại bỏ:** cặp nào là quan hệ trùng (theo cả hai chiều).
- **Nguồn link:** đọc từ nội dung gốc trong `data/raw`. Văn bản đã làm sạch thay link bằng `[link]`, nên không model nào thấy tiêu đề của câu đáp án.
- **Kết quả:** tìm được 53.026 link; sau khi lọc còn **32.501 câu hỏi, 38.066 cặp**.
- **Cách tìm:** trong toàn bộ 310.722 câu. Câu hỏi và kho đều dùng văn bản C, riêng hai model C+Cm thì dùng văn bản C+Cm.

| Model | Cấu hình | MRR@10 | Recall@1 | Recall@10 | Recall@100 |
|---|---|---|---|---|---|
| BM25 | C | 0,118 | 0,068 | 0,210 | 0,427 |
| e5 gốc | C | 0,161 | 0,094 | 0,284 | 0,534 |
| **Hướng 1 (Hung)** | **C** | **0,204** | **0,121** | **0,355** | **0,617** |
| **Hướng 1 (Hung)** | **C+Cm** | **0,209** | **0,124** | **0,364** | **0,626** |
| Hướng 2 (seed 13) | C | 0,172 | 0,099 | 0,308 | 0,583 |
| Hướng 2 (seed 13) | C+Cm | 0,171 | 0,096 | 0,312 | 0,596 |

Chênh lệch Recall@10 (bootstrap ghép cặp, KTC 95%):

| So sánh | Mọi câu (32.501) | Đăng sau 06/07/2023 (1.144) | Trong phần test của Hung (3.292) |
|---|---|---|---|
| Hướng 1 C − e5 gốc C | +0,071 [+0,067, +0,076] | +0,082 [+0,059, +0,106] | +0,076 [+0,061, +0,090] |
| Hướng 2 C − e5 gốc C | +0,024 [+0,019, +0,029] | +0,005 [−0,023, +0,032] | +0,032 [+0,015, +0,047] |
| Hướng 2 C − Hướng 1 C | **−0,047** [−0,052, −0,042] | −0,078 [−0,106, −0,050] | −0,044 [−0,060, −0,028] |
| Hướng 1: C+Cm − C | +0,009 [+0,007, +0,012] | +0,012 [+0,000, +0,025] | +0,012 [+0,004, +0,019] |
| Hướng 2: C+Cm − C | +0,004 [−0,000, +0,008] | −0,016 [−0,038, +0,006] | +0,004 [−0,009, +0,016] |

- **Ở đề này, Hướng 1 tốt hơn Hướng 2.** Kết quả ngược với đề câu trùng, và giữ nguyên trong cả ba nhóm câu hỏi.
- **Hướng 2 gần như không hơn e5 gốc với câu hỏi mới.** Trên các câu đăng sau ngày bắt đầu tập test, chênh lệch là +0,005, không có ý nghĩa thống kê. Điều này khớp với mục 4.5: Hướng 2 chủ yếu học nhận ra các câu gốc quen thuộc, chưa học được cách tìm câu liên quan nói chung.
- **Hướng 1 tổng quát tốt hơn.** Nó được train để bắt chước teacher chấm mức liên quan về nội dung, nên phù hợp với kiểu "liên quan" này.
- **Comment giúp rất ít ở đề này.** Hướng 1 tăng khoảng +0,01. Hướng 2 không có thay đổi rõ ràng.

**Kết luận chung của hai đề:** hai hướng mạnh ở hai việc khác nhau, không bên nào thua toàn diện.

| Việc | Hướng tốt hơn |
|---|---|
| Tìm câu gốc của câu trùng | Hướng 2 (MRR@10 0,184 so với 0,110) |
| Tìm câu liên quan cho câu hỏi bình thường | Hướng 1 (MRR@10 0,204 so với 0,172) |

Với web app nhận câu hỏi bất kỳ, nên mặc định dùng Hướng 1. Hướng 2 hợp với việc gợi ý "câu này có thể trùng với…".

**Hạn chế của đề này:**

- **Đáp án không đầy đủ.** Người hỏi chỉ dán vài link chứ không liệt kê hết mọi câu liên quan, nên điểm tuyệt đối thấp hơn thực tế. Hai hệ thống bị ảnh hưởng như nhau, nên so sánh giữa chúng vẫn dùng được.
- **"Liên quan" ở đây gồm nhiều kiểu:** câu đã thử mà không được, câu tham khảo, câu gần giống. Đây không phải định nghĩa duy nhất của gợi ý tốt.
- **Hướng 2 mới chạy 1 seed (13)** ở đề này.
- **Câu hỏi có thể là bài trong tập train của Hướng 2** (ví dụ một câu gốc từng xuất hiện trong cặp train). Nhóm câu đăng sau ngày bắt đầu tập test không bị vấn đề này.

## 4. Các phát hiện mới

### 4.1 Comment chỉ có ích rõ sau khi fine-tune

Với BM25 và e5 gốc, thêm comment gần như không đổi MRR@10 trên toàn bộ query. Sau fine-tune, model học được cách dùng comment.

### 4.2 Lợi ích chủ yếu đến từ comment ở các bài trong kho

Dùng **cùng một model** (train trên C+Cm), bật và tắt comment ở từng phía lúc tìm. Trung bình 3 seed, toàn bộ query:

| Query | Bài trong kho | MRR@10 | So với không comment |
|---|---|---|---|
| C | C | 0,145 | |
| C+Cm | C | 0,153 | +0,008 |
| C | C+Cm | 0,183 | **+0,038** |
| C+Cm | C+Cm | 0,184 | +0,040 |

Với e5 gốc thì ngược lại: comment ở query giúp (+0,013), comment ở bài trong kho làm hại (−0,006). Riêng trên query đăng sau 06/07/2023, mức giúp của comment ở query chỉ còn +0,002 (không đáng kể).

> Đính chính: trước đó mình báo "chỉ thêm comment cho query: −0,005" ở model fine-tune. Con số đó so hai model khác nhau (model C+Cm với model C) nên không đúng để kết luận về từng phía. Bảng trên dùng một model.

### 4.3 Model train có comment thì cần comment

Model train trên C+Cm nhưng lúc tìm không được đọc comment (0,145) **thấp hơn** model train trên C (0,156): −0,011 [−0,015, −0,008]. Khi triển khai, nếu không có comment thì nên dùng model C.

### 4.4 Comment "từ tương lai" làm kết quả đẹp hơn thật

Hai loại comment không thể có lúc dùng thật:

- **Ở câu hỏi đầu vào:** 30,6% comment trên các câu bị đóng vì trùng được viết sau lúc đóng, có câu chỉ thẳng đến câu gốc. Thiết kế đã loại chúng ngay từ đầu.
- **Ở các bài trong kho (phát hiện sau khi train):** 27,9% comment trên các câu gốc của tập test được viết **sau** khi câu hỏi đầu vào được đăng.

Để đo loại thứ hai: chỉ giữ comment của bài trong kho viết trước ngày bắt đầu tập test (06/07/2023), rồi chấm trên 3.696 query đăng sau ngày đó.

Các mức đánh giá, từ lạc quan đến sát thực tế (MRR@10, C+Cm so với C):

| Cách đánh giá | Mức tăng, KTC 95% | Seed |
|---|---|---|
| Toàn bộ query, mọi comment | +0,028 [+0,023, +0,034] | 3 |
| Query đăng sau 06/07/2023, mọi comment | +0,023 [+0,016, +0,030] | 3 |
| Như trên, comment của kho cắt tại 06/07/2023 | **+0,019** [+0,012, +0,026] | 3 |
| Như trên, và query chưa có comment (câu vừa đăng) | **+0,010** [+0,005, +0,016] | 3 |

Trên cùng nhóm query, cắt theo thời gian làm mức tăng giảm từ +0,023 xuống +0,019, tức khoảng 18% lợi ích đến từ comment viết sau. Mức của C trên nhóm này là 0,132, nên +0,019 tương đương khoảng +14% và +0,010 khoảng +8%.

Kiểm tra này chỉ cắt comment **lúc đánh giá**. Lúc train, model vẫn đọc mọi comment.

### 4.5 Fine-tune không giúp với câu gốc chưa từng gặp

Tách query theo việc câu gốc của nó có xuất hiện trong cặp train hay không (3 seed):

| Nhóm | Số query | e5 gốc C | Fine-tune C | Fine-tune C+Cm |
|---|---|---|---|---|
| Câu gốc đã gặp | 5.387 | 0,061 | 0,149 | 0,182 |
| Câu gốc chưa gặp | 1.429 | 0,184 | 0,184 | 0,194 |

- Với câu gốc chưa gặp, fine-tune trên C bằng e5 gốc: −0,001 [−0,017, +0,016].
- Comment ở nhóm này: MRR@10 +0,010 [−0,003, +0,024], chưa có ý nghĩa thống kê. Riêng Recall@100 tăng +0,036 [+0,017, +0,056].

**Diễn giải (chưa kiểm chứng):** model chủ yếu học nhận ra những câu gốc hay được dùng để đóng câu trùng. Điều này vẫn có ích, vì 79% query test trỏ tới câu gốc đã gặp. Nhưng không nên nói model "hiểu tốt hơn" câu hỏi nói chung. Hai nhóm cũng khác nhau về bản chất (e5 gốc đã chênh 0,061 và 0,184), nên không so ngang giữa hai hàng.

### 4.6 Ablation (chỉ seed 13)

So với C+Cm cùng seed:

| Bỏ gì khỏi comment | MRR@10 | Recall@100 |
|---|---|---|
| Comment ít thông tin (`is_low_info`) | −0,000 (không đáng kể) | −0,005 (không đáng kể) |
| Comment có link | −0,002 (không đáng kể) | **−0,011** [−0,017, −0,005] |

- Lọc comment ít thông tin không làm model tốt lên.
- Lợi ích của comment **không** chủ yếu đến từ link do người dùng dán: bỏ hết comment có link, C+Cm vẫn hơn C +0,025.

### 4.7 Mức tuyệt đối còn khiêm tốn

Fine-tune gần gấp đôi MRR@10 của e5 gốc, nhưng model tốt nhất vẫn chỉ đưa được câu gốc vào top 10 ở khoảng 34% query, và vào top 100 ở khoảng 60%.

## 5. Hạn chế cần ghi trong báo cáo

- Nhãn trùng không đầy đủ: một câu tìm được có thể trùng thật nhưng chưa ai đánh dấu, và bị tính là sai.
- Chỉ có tag `python`.
- Kho tìm kiếm gồm cả câu đăng sau câu hỏi đầu vào. Điều này áp dụng như nhau cho C và C+Cm.
- Ablation chỉ có 1 seed.
- Seed 13 train trên Colab, các seed khác train trên máy cá nhân. Model seed 13 tải về máy cho lại kết quả như trên Colab (top 10 trùng 99,7%). Nửa sau của seed 87 và hai ablation dùng hàm GELU của PyTorch thay cho kernel tải từ Hugging Face (cùng một hàm toán học). So sánh C với C+Cm luôn nằm trong cùng một seed.
- Chỉ thử một cỡ model và một cách ghép comment (nối vào cuối bài).

## 6. Đề xuất câu kết luận

> Trên bài toán tìm câu gốc của câu hỏi trùng, thêm comment vào đầu vào của bi-encoder đã fine-tune làm tăng MRR@10 từ 0,156 lên 0,184. Khoảng một phần năm lợi ích đến từ comment chưa tồn tại lúc hỏi. Với câu hỏi vừa đăng và kho chỉ gồm comment đã có, mức tăng còn khoảng 8%. Lợi ích chủ yếu đến từ comment của các câu đã có trong kho, và tập trung ở các câu gốc đã gặp khi train.

## 7. Tái lập

| Việc | Lệnh hoặc file |
|---|---|
| Train và xếp hạng | `scripts/model_run_all.py`, `notebooks/model_colab.ipynb` |
| Kho cắt theo thời gian | `python -m so_recommender.models.contrastive snapshot`, rồi `dense --variants cm_snap cmd_snap` |
| Bảng chuẩn | `python -m so_recommender.models.contrastive report` → `reports/model/metrics_test.md`, `compare_test.csv` |
| Số bổ sung (mục 4.2–4.6) | `python scripts/model_findings.py` → `reports/model/findings_numbers.json` |
| Model của Hung trên cùng đề (mục 3.1) | Đặt model của Hung vào `data/hung_models/attempt_01_cm`, `attempt_02_c`, cùng `shuffle_order.json` (mục `[hung]` trong `config/model.toml`), rồi chạy `python scripts/model_compare_hung.py` → `reports/model/compare_hung_*` |
| Đề câu liên quan (mục 3.2) | Cần vector đã encode của cả hai hướng (`model_compare_hung.py` và `export_web_index.py`), rồi chạy `python scripts/model_related_eval.py` → `reports/model/related_links_*` |

Cách đánh giá cắt theo thời gian được ghi ở `docs/decisions.md` (D20) và `docs/11_model.md`. Chưa commit gì.
