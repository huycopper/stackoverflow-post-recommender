# 11. Model và đánh giá

Câu hỏi nghiên cứu: **thêm comment của câu hỏi (`C+Cm`) có giúp tìm câu trùng tốt hơn chỉ dùng tiêu đề và nội dung (`C`) không?** Quyết định và lý do: [decisions.md](decisions.md), D19 và D20. Code: `src/so_recommender/models/contrastive/`. Tham số: `config/model.toml`.

## Bài toán

- **Query:** một câu hỏi bị đóng vì trùng.
- **Câu đúng:** các câu gốc mà người dùng Stack Overflow đã chỉ ra khi đóng câu đó (`duplicate_pairs.parquet`, chỉ lấy cặp có cả hai câu trong dữ liệu sạch).
- **Kho tìm kiếm:** toàn bộ 310.722 câu hỏi sạch. Câu query tự nó bị bỏ khỏi kết quả.
- **Chấm "lọc" (filtered):** câu cách query hoặc câu gốc của nó đúng một liên kết trùng (ví dụ câu trùng khác của cùng câu gốc) bị bỏ khỏi bảng xếp hạng trước khi chấm. Đó gần như chắc chắn cũng là câu cùng nội dung, chỉ là không ai đánh dấu cho query này, nên không tính là sai.

## Chia tập

Chia theo **ngày đóng câu**: 80% query đóng sớm nhất để train, 10% tiếp theo để val, 10% đóng muộn nhất để test (`[split]`).

- Không chia theo nhóm câu trùng được, vì một nhóm liên thông chứa 39.637 câu và 55% số cặp.
- Mọi cặp có một đầu là query của val hoặc test đều bị bỏ khỏi train. Câu query của val và test cũng không được chọn làm hard negative.
- Câu gốc của query test có thể đã xuất hiện trong train (câu gốc "kinh điển" có hàng trăm câu trùng). Lúc dùng thật cũng vậy. Báo cáo tách riêng hai nhóm: câu gốc **đã gặp** và **chưa gặp** trong train.

Số liệu của lần chạy: `reports/model/prepare_stats.json`.

## Văn bản đầu vào

| Cấu hình | Nội dung |
|---|---|
| `c` | Tiêu đề + nội dung (bỏ khối code, như `documents`), cắt ở 376 token |
| `cm` | Đúng chuỗi `c`, thêm comment của câu hỏi (cũ trước), cắt ở 128 token |
| `cm_info` | Như `cm` nhưng bỏ comment có cờ `is_low_info` (ablation) |
| `cm_nolink` | Như `cm` nhưng bỏ comment có `[link]` (ablation, xem dưới) |
| `cmq` | Query dùng `cm`, câu trong kho dùng `c` |
| `cmd` | Query dùng `c`, câu trong kho dùng `cm` |
| `cm_snap` | Như `cm`, nhưng comment của câu trong kho chỉ lấy loại viết trước ngày bắt đầu tập test (D20) |
| `cmd_snap` | Như `cmd`, kho cắt comment như `cm_snap` (D20) |

- Số token đếm bằng tokenizer của e5-small-v2. Cắt tại ranh giới token trên chuỗi gốc, không decode lại.
- Cộng tiền tố `query: ` và token đặc biệt, tổng vẫn ≤ 512 (giới hạn của model).
- **Comment viết sau lúc câu bị đóng thì bỏ** (chỉ áp cho câu bị đóng vì trùng). 30,6% comment dưới câu trùng viết sau lúc đóng, có câu nhắc thẳng tới câu gốc.
- Comment của **câu trong kho** không cắt theo thời gian ở `cm`. 27,9% comment dưới các câu gốc của tập test viết sau khi query được đăng, nên có thêm `cm_snap` và `cmd_snap` để đo (D20).
- BM25 đọc đúng các chuỗi này.
- **Vì sao có `cm_nolink`:** trước lúc đóng, 9,1% comment dưới query có `[link]` (link tới bài Stack Exchange khác, đã bị thay chữ ở bước làm sạch). Trong tập test, 865 trên 4.166 query có comment (21%) có ít nhất một comment như vậy. Người dán link thường đã tìm ra câu gốc và tả lại nó (ví dụ "The answer here [link] does not use the read_sql_query shortcut"). Nếu `cm` hơn `c` mà `cm_nolink` không hơn, phần lợi chủ yếu đến từ người đã tìm hộ câu gốc, chứ không phải từ nội dung comment nói chung.

## Hệ thống

| Tên | Mô tả |
|---|---|
| `bm25` | BM25 (bm25s, k1 = 1,5, b = 0,75, bỏ stopword tiếng Anh) |
| `e5_zero` | `intfloat/e5-small-v2` nguyên bản, tiền tố `query: ` cho cả hai phía (cách e5 khuyên cho bài toán đối xứng như tìm câu trùng) |
| `e5_ft_s<seed>` | e5-small-v2 fine-tune riêng cho mỗi cấu hình, 3 seed |

**Fine-tune:**
- Dữ liệu là bộ ba (câu trùng, câu gốc, 1 hard negative) của tập train. Hard negative là câu đứng đầu BM25 trên `c` mà không phải câu đúng, không nằm trong danh sách bỏ qua, không phải query val/test. Hai cấu hình dùng chung hard negative.
- Loss: multiple negatives ranking (negative trong batch + hard negative), tính bằng GradCache (`CachedMultipleNegativesRankingLoss`, mỗi lượt 16 bộ ba). Kết quả giống batch 64 thường nhưng vừa bộ nhớ T4: batch 64 tính một lần bị hết bộ nhớ GPU (thử ngày 10/12/2026). Batch sampler không cho một chuỗi xuất hiện hai lần trong batch.
- 2 epoch, batch 64, learning rate 3e-5, warmup 10%, fp16.
- Mỗi 250 bước đo MRR@10 trên val: 2.000 query val, kho gồm câu gốc của chúng và 30.000 câu ngẫu nhiên. Giữ checkpoint tốt nhất.

### Vì sao chọn model này

Mỗi lựa chọn dựa trên một đặc điểm đo được của dữ liệu:

| Đặc điểm của dữ liệu | Số đo | Lựa chọn |
|---|---|---|
| Câu trùng ít dùng chung từ | 34,6% cặp không chung từ nào ở tiêu đề. Với nhóm này trên tập test, BM25 đạt MRR@10 0,017, e5 fine-tune 0,079 (`c`, seed 13) | Tìm theo nghĩa bằng embedding, không chỉ theo từ khóa |
| Kho lớn | 310.722 câu | Bi-encoder: mã hóa kho một lần, mỗi query chỉ mã hóa thêm một câu. Cross-encoder phải chạy lại cho từng cặp |
| Văn bản dài hơn một câu | Đo trên 40.000 câu: `c` trung vị 114 token, 42% dài hơn 128 token. `cm` trung vị 172, 22% dài hơn 256 token | Encoder đọc được 512 token |
| Chỉ có nhãn dương | 76.406 cặp trùng, không có nhãn "không trùng" | Loss tương phản, negative lấy trong batch và từ BM25 |
| Câu gốc lặp lại nhiều | 6,4% câu gốc giữ 55,6% số cặp | Batch không chứa trùng văn bản; báo cáo tách câu gốc đã gặp và chưa gặp |
| Hai phía cùng loại văn bản | Query và câu gốc đều là câu hỏi | Một encoder dùng chung, cùng tiền tố `query: ` |
| Tiếng Anh, chuyên ngành Python | Kho chỉ có câu gắn tag `python` | Encoder tiếng Anh có sẵn, fine-tune trên cặp trùng |

**Chọn encoder cụ thể bằng tiêu chí biết trước khi train** (số liệu lấy từ model card trên Hugging Face, tra ngày 23/12/2026):

| Encoder | Tham số | Chiều vector | Đọc tối đa | StackOverflowDup (MAP) | AskUbuntuDup (MAP) | Kết luận |
|---|---|---|---|---|---|---|
| `e5-small-v2` | 33 triệu | 384 | 512 | 49,9 | 58,1 | Đạt mọi điều kiện, được dùng |
| `bge-small-en-v1.5` | 33 triệu | 384 | 512 | 53,6 | 62,6 | Đạt mọi điều kiện, dùng để đối chứng (D22) |
| `gte-small` | 33 triệu | 384 | 512 | 52,0 | 61,7 | Đạt mọi điều kiện, chưa chạy |
| `e5-base-v2` | 109 triệu | 768 | 512 | 50,3 | 59,0 | Nặng gấp 3,3 lần `e5-small-v2`, điểm chỉ hơn 0,4 và 0,9 |
| `all-MiniLM-L6-v2` | 23 triệu | 384 | 256 | | | Loại: 22% văn bản `cm` dài hơn 256 token; đã train sẵn trên cặp câu trùng Stack Exchange |
| `multilingual-e5-small` | 118 triệu | 384 | 512 | | | Loại: dữ liệu chỉ có tiếng Anh, phần lớn tham số là từ vựng đa ngôn ngữ |
| `bert-base-uncased`, `codebert-base` | khoảng 110 triệu (BERT) | 768 | 512 | | | Loại: chưa được train để so câu bằng cosine; code bị bỏ khỏi đầu vào nên không cần model đọc code |

- **Miền dữ liệu:** E5 được pretrain trên khoảng 270 triệu cặp, trong đó có cặp (câu hỏi, câu trả lời được upvote) của Stack Exchange (Wang và cộng sự, 2022, mục 3). Bài báo không nêu cặp câu trùng trong nguồn này.
- **Đầu vào đối xứng:** model card của E5 hướng dẫn dùng `query: ` cho cả hai phía với bài toán đối xứng.
- **Tiêu chí không chọn ra một model duy nhất.** Ba model cỡ nhỏ đều đạt, và trên hai benchmark câu trùng ở trên `bge-small` và `gte-small` cao hơn `e5-small-v2`. D19 không ghi lý do chọn e5-small-v2 thay vì hai model kia. D22 chạy lại với `bge-small` để xem kết luận có phụ thuộc encoder không.

## Chỉ số và kiểm định

- **Chỉ số:** MRR@10 (chỉ số chính), Recall@1/5/10/20/100, nDCG@10 (gain nhị phân). Tính trên từng query, rồi lấy trung bình.
- **Nhiều seed:** báo cáo trung bình ± độ lệch chuẩn qua 3 seed.
- **So `cm` với `c`:** bootstrap ghép cặp theo query (10.000 lần lấy mẫu) trên hiệu số từng query, với điểm mỗi query đã lấy trung bình qua các seed. Chỉ ghép các seed có đủ cả hai cấu hình, nên ablation (1 seed) được so với `c` của chính seed đó. Cho khoảng tin cậy 95% và p hai phía.
- **Tách nhóm:** query có comment; câu gốc đã gặp hoặc chưa gặp trong train; query đăng sau ngày bắt đầu tập test. Query không có comment vẫn có thể đổi kết quả giữa `c` và `cm`, vì các câu trong kho cũng được thêm comment.
- **Tách theo phía:** `cmq` chỉ thêm comment cho query (kho để `c`), `cmd` chỉ thêm comment cho kho (query để `c`). Với model fine-tune, hai cấu hình này dùng model train trên `cm`.

## Kết quả (tập test 6.816 query, 11/12/2026)

| Model | Cấu hình | Số lần chạy | MRR@10 | Recall@1 | Recall@10 | Recall@100 |
|---|---|---|---|---|---|---|
| `bm25` | `c` | 1 | 0,052 | 0,027 | 0,107 | 0,255 |
| `bm25` | `cm` | 1 | 0,052 | 0,026 | 0,112 | 0,264 |
| `e5_zero` | `c` | 1 | 0,087 | 0,047 | 0,168 | 0,350 |
| `e5_zero` | `cm` | 1 | 0,086 | 0,045 | 0,176 | 0,372 |
| `e5_ft` | `c` | 3 | 0,156 | 0,085 | 0,307 | 0,550 |
| `e5_ft` | `cm` | 3 | 0,184 | 0,108 | 0,339 | 0,605 |

**`cm` so với `c`, model fine-tune (MRR@10, khoảng tin cậy 95%, 3 seed):**

| Cách đánh giá | Mức tăng |
|---|---|
| Toàn bộ query, mọi comment | +0,028 [+0,023, +0,034] |
| Query đăng sau 06/07/2023, mọi comment | +0,023 [+0,016, +0,030] |
| Như trên, comment của kho cắt tại 06/07/2023 (`cm_snap`) | +0,019 [+0,012, +0,026] |
| Như trên, query không có comment (`cmd_snap`) | +0,010 [+0,005, +0,016] |

Điểm chính:
- Lợi ích chủ yếu đến từ comment của các câu trong kho. Dùng cùng một model (train trên `cm`): thêm comment cho kho +0,038, cho query +0,008.
- Với 1.429 query có câu gốc chưa gặp trong train, fine-tune trên `c` không hơn `e5_zero` (−0,001 [−0,017, +0,016]), và `cm` hơn `c` chưa có ý nghĩa thống kê (+0,010 [−0,003, +0,024]).

### Thí nghiệm thêm về loss và encoder (D22, 23/12/2026)

Bảng này dùng seed 13, so với bản chính cùng seed. Ba seed lệch nhau tới 0,006 ở τ = 20 và tới 0,020 ở τ = 50, nên chênh lệch nhỏ giữa các dòng một seed chưa kết luận được. Riêng τ = 50 đã chạy đủ ba seed, xem bảng tiếp theo. Số đầy đủ, gồm tập val: `reports/model/experiments.json`.

| Cấu hình loss (đầu vào `c` nếu không ghi khác) | MRR@10 | Câu gốc đã gặp | Câu gốc chưa gặp | Chênh lệch so với bản chính |
|---|---|---|---|---|
| Bản chính: có hard negative, τ = 20 | 0,156 | 0,148 | 0,186 | |
| Bỏ hard negative | 0,120 | 0,092 | 0,226 | −0,036 [−0,041, −0,030] |
| τ = 10 | 0,126 | 0,112 | 0,177 | −0,030 [−0,035, −0,025] |
| τ = 50 | 0,177 | 0,175 | 0,186 | +0,021 [+0,018, +0,025] |
| τ = 20, đầu vào `cm` | 0,183 | 0,181 | 0,192 | +0,027 [+0,021, +0,034] |
| τ = 50, đầu vào `cm` | 0,207 | 0,207 | 0,208 | +0,024 [+0,021, +0,028] so với `cm` τ = 20 |

So τ = 20 với τ = 50, trung bình ba seed (13, 42, 87), tập test:

| Cấu hình | MRR@10 | Recall@10 | Recall@100 | Câu gốc đã gặp | Câu gốc chưa gặp |
|---|---|---|---|---|---|
| `c`, τ = 20 (bản chính) | 0,156 | 0,307 | 0,550 | 0,149 | 0,184 |
| `c`, τ = 50 | 0,170 | 0,327 | 0,576 | 0,165 | 0,187 |
| `cm`, τ = 20 (bản chính) | 0,184 | 0,339 | 0,605 | 0,182 | 0,194 |
| `cm`, τ = 50 | 0,207 | 0,370 | 0,634 | 0,207 | 0,205 |

| Mức tăng của `cm` so với `c` (MRR@10) | τ = 20 | τ = 50 |
|---|---|---|
| Test, tất cả | +0,028 [+0,023, +0,034] | +0,037 [+0,031, +0,043] |
| Test, câu gốc chưa gặp | +0,010 [−0,003, +0,024] | +0,018 [+0,006, +0,031] |
| Val, tất cả | +0,022 [+0,017, +0,027] | +0,028 [+0,023, +0,034] |
| Val, câu gốc chưa gặp | +0,007 [−0,005, +0,020] | +0,011 [−0,003, +0,024] |
| Val và test gộp, câu gốc chưa gặp (phân tích thêm) | +0,009 [+0,000, +0,018] | +0,015 [+0,006, +0,025] |

Khoảng tin cậy chỉ tính biến động giữa các query, không tính biến động giữa các seed. Ở τ = 50, mức tăng của từng seed trên test là +0,030, +0,029 và +0,051.

| Encoder | `c` | `cm` | `cm` so với `c` |
|---|---|---|---|
| e5-small-v2 chưa train | 0,087 | 0,086 | −0,001 [−0,004, +0,003] |
| e5-small-v2 fine-tune | 0,156 | 0,183 | +0,027 [+0,021, +0,034] |
| bge-small-en-v1.5 chưa train | 0,121 | 0,131 | +0,011 [+0,007, +0,015] |
| bge-small-en-v1.5 fine-tune | 0,131 | 0,166 | +0,035 [+0,029, +0,041] |
| e5-base-v2 chưa train | 0,092 | 0,095 | +0,003 [−0,001, +0,007] |

- **Comment giúp ích ở cả hai encoder đã fine-tune.** Với câu gốc chưa gặp, mức tăng chưa có ý nghĩa thống kê ở cả hai.
- **Hard negative làm điểm chung tăng nhưng làm nhóm câu gốc chưa gặp giảm.** Bỏ nó đi thì số ứng viên mỗi query cũng giảm từ 128 xuống 64, nên chưa tách được hai tác động. Có thể một số hard negative là câu trùng chưa ai đánh dấu; giả thuyết này chưa kiểm tra.
- **τ = 20 (mặc định của thư viện) chưa phải giá trị tốt nhất.** Trung bình ba seed, τ = 50 hơn +0,014 [+0,011, +0,016] với `c` và +0,022 [+0,020, +0,025] với `cm` trên test; trên val là +0,013 và +0,019. Seed nào cũng tăng. Kết quả chính vẫn giữ τ = 20, vì đã chốt trước khi chạy; đổi hay không do nhóm quyết định.
- **Kết luận về comment không phụ thuộc τ.** Ở τ = 50, `cm` hơn `c` trên cả test và val. Với câu gốc chưa gặp, mức tăng ở τ = 50 có ý nghĩa thống kê trên test và khi gộp val với test, nhưng riêng val thì không. Phép gộp được thêm sau khi đã thấy kết quả seed 13.
- **Không dùng bảng encoder làm lý do chọn model:** encoder đã chọn trước khi có các số này, và siêu tham số chưa dò cho encoder nào.

### Phân tích lỗi

100 query lấy ngẫu nhiên trong số query mà `e5_ft_s13` với `cm` không đưa câu gốc vào top 10. Phân loại một lần, có dùng mô hình ngôn ngữ hỗ trợ, cần người trong nhóm rà lại (`reports/model/error_labels.csv`): 34 câu top 3 đã có câu hỏi tương đương nhưng nhãn trỏ tới bài khác, 28 câu cùng chủ đề khác vấn đề, 16 câu mà nguyên nhân nằm ở code hoặc thông báo lỗi bị bỏ khỏi đầu vào, 16 câu mà câu gốc diễn đạt khác, 6 câu mà nhãn chỉ liên quan một phần.

Chi tiết, ablation, hạn chế và so với bản của Hung: [reports/model/so_sanh_va_phat_hien.md](../reports/model/so_sanh_va_phat_hien.md).

## Cách chạy

Trên máy (cần `uv sync --group model`):

```powershell
uv run --group model python -m so_recommender.models.contrastive prepare
uv run --group model python -m so_recommender.models.contrastive snapshot
uv run --group model python -m so_recommender.models.contrastive bm25
uv run --group model python -m so_recommender.models.contrastive dense --system e5_zero --model intfloat/e5-small-v2
```

`snapshot` phải chạy ngay sau `prepare`: nó thêm văn bản của `cm_snap` và `cmd_snap` mà các lệnh `bm25`, `dense` cần.

Train và encode cho model fine-tune chạy trên Colab bằng `notebooks/model_colab.ipynb`:

1. Chạy `python scripts/model_bundle.py` để đóng gói code và `data/model/*.parquet` thành một file zip.
2. Tải file zip lên Google Drive.
3. Chạy notebook. Kết quả ghi thẳng vào Drive, nên phiên Colab bị ngắt thì chạy lại sẽ bỏ qua các lần train đã xong.

Hoặc train trên máy có GPU (đã chạy trên RTX 4050 6 GB), bị dừng thì chạy lại đúng lệnh:

```powershell
uv run --group model python scripts/model_run_all.py
```

Script này tắt việc tải kernel GELU từ Hugging Face (`USE_HUB_KERNELS=0`): một lần mạng lỗi đã làm dừng cả lần chạy.

Notebook và script chưa gồm `cm_snap`, `cmd_snap` cho model fine-tune. Chạy thêm cho từng seed (thay `13`):

```powershell
uv run --group model python -m so_recommender.models.contrastive dense --system e5_ft_s13 --model "data/model/models/e5_ft__{variant}__s13" --variants cm_snap cmd_snap
```

Sau khi đủ ranking trong `data/model/rankings/` (tải từ Drive nếu train trên Colab):

```powershell
uv run --group model python -m so_recommender.models.contrastive report
```

```powershell
uv run --group model python scripts/model_findings.py
```

Thí nghiệm của D22 (chạy lại sẽ bỏ qua bước đã xong), rồi chấm điểm, vẽ đường cong học và tổng hợp lỗi:

```powershell
uv run --group model python scripts/model_experiments.py
```

```powershell
uv run --group model python scripts/model_experiments_report.py
```

```powershell
uv run --group model python scripts/model_learning_curves.py
```

```powershell
uv run --group model python scripts/model_error_analysis.py summary
```

Kết quả ở `reports/model/`: `metrics_test_*.csv` (bảng theo nhóm query), `compare_test.csv` (bootstrap), `metrics_test.md`, `findings_numbers.json` (số bổ sung).

## Phân tích: comment giúp ở phía nào (e5 nguyên bản, 10/12/2026)

Tính trên tập test (6.816 query) bằng `scripts/model_side_analysis.py`, dùng ranking và embedding của `e5_zero`. Phần này chỉ đúng cho **e5 nguyên bản**. Với model fine-tune, chiều ngược lại: lợi ích đến từ phía kho (mục Kết quả). Ngoài ra, trên 3.696 query đăng sau 06/07/2023, mức tăng của `cmq` chỉ còn +0,002 (không đáng kể), nên mức tăng ở mục 1 chủ yếu đến từ các query cũ.

**1. Comment trên query giúp nhiều nhất cho câu hỏi ngắn và câu có nhiều comment.** Bảng dưới là mức tăng MRR@10 của `cmq` so với `c`, trên 4.166 query có comment.

| Độ dài tiêu đề + nội dung của query | Số query | MRR@10 với `c` | Mức tăng |
|---|---|---|---|
| ≤ 51 từ | 1.075 | 0,073 | +0,038 |
| 52–75 từ | 1.021 | 0,088 | +0,018 |
| 76–109 từ | 1.031 | 0,084 | +0,018 |
| > 109 từ | 1.039 | 0,087 | +0,010 |

| Số comment của query | 1 | 2 | 3–4 | ≥ 5 |
|---|---|---|---|---|
| Mức tăng MRR@10 | +0,008 | +0,010 | +0,031 | +0,042 |

Câu hỏi mới viết càng thiếu thì comment (người khác hỏi lại, người hỏi bổ sung lỗi) càng bù được nhiều.

**2. Comment trên câu trong kho làm kết quả kém đi vì query và kho lệch dạng chữ, không phải vì comment làm loãng câu gốc.**

Giả thuyết "comment làm loãng câu gốc" không đúng:
- Câu gốc của query test có trung bình 2,3 comment, bằng toàn kho.
- Thêm comment chỉ làm độ tương đồng giữa query và câu gốc giảm 0,0009.

Cơ chế thật là lệch dạng chữ:
- Trong `cmd`, query chỉ có tiêu đề + nội dung.
- 30% câu trong kho không có comment, nên văn bản của chúng vẫn cùng dạng với query.
- Những câu này chen lên top. Câu gốc thì 74% có comment, nên bị đẩy xuống.

| | Số lượt | Tỉ lệ có comment | Comment trung bình |
|---|---|---|---|
| Câu chen vào top 10 khi chuyển `c` → `cmd` | 26.115 | 78% | 2,5 |
| Câu bị đẩy khỏi top 10 | 26.110 | 93% | 3,5 |
| Toàn kho | | 70% | 2,3 |

Các câu xuất hiện nhiều nhất trong top 10 của `cmd` là câu về `IndentationError` không có comment. Một câu như vậy tăng từ 156 lên 213 lần có mặt trong top 10 của các query.

**Hệ quả (cho e5 nguyên bản):** nếu thêm comment cho các câu trong kho thì phải thêm cả cho query (`cm`), để hai phía cùng dạng. Kết luận chung của đề tài lấy theo model fine-tune ở mục Kết quả.

## Giới hạn đã biết

- Chỉ có tag `python`, nên kết luận chỉ đúng cho câu hỏi Python.
- Câu trùng chưa từng bị ai đánh dấu sẽ bị tính là sai. Chấm "lọc" chỉ bớt được phần câu cách một liên kết.
- 247 trên 68.151 query (0,36%; 15 query trong tập test) còn câu kiểu "Exact duplicate: [link]" do người hỏi tự viết trong nội dung. Link đã thành `[link]` nên không lộ câu gốc, chỉ lộ việc câu này là câu trùng. Số này quá nhỏ để ảnh hưởng tới kết quả, nên giữ nguyên.
- Lúc train, model đọc mọi comment của câu gốc, kể cả loại viết sau câu trùng. `cm_snap` chỉ cắt lúc đánh giá.
- Kho tìm kiếm gồm cả câu đăng sau query. Điều này áp dụng như nhau cho `c` và `cm`.
- Trừ τ = 50 (ba seed), ablation, thí nghiệm loss và encoder khác chỉ có 1 seed. Siêu tham số chưa dò: τ = 50 tốt hơn τ = 20 của bản chính, cả với `c` và `cm` (D22). Chưa thử τ trên 50.
