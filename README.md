# Stack Overflow Post Recommender (Content + Comments)

Capstone project môn **Introduction to Data Science (IT4142E)**, HUST, học kỳ 2026.1.

Hệ thống gợi ý **top-K câu hỏi Stack Overflow liên quan nhất** cho một câu hỏi đầu vào, và trả lời câu hỏi nghiên cứu:

> Thêm thông tin từ **comment** có giúp gợi ý tốt hơn so với chỉ dùng **nội dung bài viết** không?

**Trạng thái (14/12/2026):** đã thu thập xong dữ liệu (311.963 câu hỏi, tag `python`, 300 trang seed) và làm sạch còn 310.722 câu, có EDA trong `reports/eda/`. Xem [docs/09_roadmap.md](docs/09_roadmap.md).

## Đọc gì trước

| Bạn là | Đọc |
|---|---|
| Thành viên mới, hoặc AI agent | [AGENTS.md](AGENTS.md), sau đó [docs/01_project_brief.md](docs/01_project_brief.md) |
| Làm ETL, EDA | [03_data_source](docs/03_data_source.md), [04_data_contract](docs/04_data_contract.md), [05_cleaning_pipeline](docs/05_cleaning_pipeline.md) |
| Viết báo cáo, slide | [02_course_requirements](docs/02_course_requirements.md), [decisions.md](docs/decisions.md) |

Toàn bộ tài liệu:

1. [01_project_brief.md](docs/01_project_brief.md): bài toán, input/output, phạm vi
2. [02_course_requirements.md](docs/02_course_requirements.md): yêu cầu và tiêu chí chấm của môn, các câu trả lời của TA
3. [03_data_source.md](docs/03_data_source.md): API Stack Exchange
4. [04_data_contract.md](docs/04_data_contract.md): định dạng dữ liệu sạch
5. [05_cleaning_pipeline.md](docs/05_cleaning_pipeline.md): các bước làm sạch
6. [06_architecture.md](docs/06_architecture.md): luồng dữ liệu, thư mục, công nghệ, thư viện
8. [08_team_workflow.md](docs/08_team_workflow.md): phân công, quy tắc nhánh, PR, commit
9. [09_roadmap.md](docs/09_roadmap.md): kế hoạch, mốc, checklist
10. [decisions.md](docs/decisions.md): nhật ký quyết định
11. [10_raw_data_metadata.md](docs/10_raw_data_metadata.md): mô tả chi tiết từng thư mục và từng trường của dữ liệu thô `data/raw/`

## Thành viên

| Thành viên | Vai trò |
|---|---|
| Huy Copper | ETL + EDA |
| Nguyễn Huy | ETL + EDA |
| Hung Tran | Nghiên cứu model, viết code model |
| Nguyễn Quý Ngọc Nam | Chưa chọn |
| Lê Minh Hoàng | Chưa chọn |

Chi tiết phân công xem [docs/08_team_workflow.md](docs/08_team_workflow.md).

## Cài đặt

Cần Python 3.11 trở lên. Bộ thu thập chỉ dùng thư viện chuẩn của Python. Phần dev (pytest, ruff) cài bằng [uv](https://docs.astral.sh/uv/).

```bash
uv sync                 # tạo .venv, cài package và nhóm dev
cp .env.example .env    # điền STACKEXCHANGE_KEY (xin key ở StackApps, xem docs/03)
uv run pytest           # chạy test
uv run ruff check .     # lint
```

Không dùng uv thì chạy `python -m venv .venv`, kích hoạt venv rồi `pip install -e . pytest ruff`.

## Thu thập dữ liệu

Chạy từ thư mục gốc của repo. Cấu hình nằm ở [config/collect.toml](config/collect.toml).

```bash
uv run python -m so_recommender.collect run --max-requests 50   # chạy thử nhỏ
uv run python -m so_recommender.collect run                     # chạy đủ; chạy lại để tiếp tục
uv run python -m so_recommender.collect summary --out reports/collect_summary.json
```

- Dữ liệu thô được ghi vào `data/raw/`, tiến độ ghi vào `data/collect_state.json`. Cả thư mục `data/` không commit.
- Muốn lấy một mẫu nhỏ để xem thử thì thêm `--config config/collect_sample.toml`. Mẫu này chỉ lấy 1 trang `linked` mỗi batch và ghi riêng vào `data/sample/`.
- `summary` cho biết dữ liệu còn thiếu bao nhiêu so với số đếm của API (`answers.questions_missing_some`, `comments.on_*_expected`). Nếu thiếu, chạy `repair` để đưa phần thiếu lại vào hàng đợi, rồi chạy `run` để lấy bù:

  ```bash
  uv run python -m so_recommender.collect repair
  uv run python -m so_recommender.collect run --steps answers question_comments answer_comments
  ```
- `repair` cũng đưa lại vào hàng đợi các seed có câu `linked` bị cắt ở 100 câu, do lỗi phân trang trước ngày 14/11/2026 (D16). Sau đó chạy `run` đủ các bước (không có `--steps`) để lấy các câu liên kết còn thiếu, câu gốc, câu trả lời và comment của chúng. Chạy `repair` nhiều lần cũng không sao: seed nào đã được lấy lại thì không bị đưa vào hàng đợi lần nữa.
- Khi gần hết quota, bị API throttle hoặc bị ngắt (Ctrl+C), chương trình **tự dừng và lưu tiến độ**. Chạy lại đúng lệnh cũ để tiếp tục.
- Mỗi lúc chỉ được có **một** lần chạy dùng cùng một file state. Nếu đang có lần chạy khác thì lệnh mới dừng ngay, trả mã 3 (khóa nằm ở `data/collect_state.lock`).
- `--log-file data/logs/x.log` ghi log ra file thay vì ra màn hình.
- Chi tiết các bước và chiến lược lấy mẫu xem [docs/03_data_source.md](docs/03_data_source.md).

### Chạy tự động mỗi ngày (Windows)

Trên máy Huy Copper có một lịch Task Scheduler tên **"SO Recommender - daily collect"**. Lịch này chạy [scripts/collect_daily.ps1](scripts/collect_daily.ps1) lúc **22:00 mỗi ngày**, và chạy bù nếu lúc đó máy đang tắt. Lịch từng tắt từ 29/10/2026, sau khi thu thập xong 200 trang seed (D14). **Từ 14/11/2026 lịch bật lại (D16)**, từ 16/11 đang lấy tới 300 trang seed. Muốn bật lại sau khi đã tắt: `Enable-ScheduledTask -TaskName "SO Recommender - daily collect"`. Log ghi ở `data/logs/collect_YYYYMMDD_HHMM.log`. Mã thoát của script: 0 là đã lấy xong hết, 2 là tạm dừng vì quota (hôm sau chạy tiếp), 3 là đang có lần chạy khác.

```powershell
Get-ScheduledTask -TaskName "SO Recommender - daily collect" | Get-ScheduledTaskInfo   # lần chạy gần nhất / tiếp theo
Start-ScheduledTask -TaskName "SO Recommender - daily collect"                          # chạy ngay
Disable-ScheduledTask -TaskName "SO Recommender - daily collect"                        # tạm tắt lịch
Unregister-ScheduledTask -TaskName "SO Recommender - daily collect"                     # xóa lịch
```

Máy khác muốn tạo lịch giống vậy thì xem lệnh `Register-ScheduledTask` trong [docs/03_data_source.md](docs/03_data_source.md#chạy-tự-động-mỗi-ngày).

## Xuất dữ liệu để khám phá

Dùng để xem dữ liệu và tìm insight **trước khi** chốt các bước làm sạch. Dữ liệu ở đây **chưa làm sạch**: body vẫn là HTML, comment chưa lọc.

```bash
uv run python -m so_recommender.explore flatten   # data/raw -> data/flat/*.parquet
uv run python -m so_recommender.explore excel     # data/flat -> data/exports/explore_<ngày>.xlsx
```

- **`data/flat/`** có 5 bảng Parquet: `questions`, `answers`, `comments`, `duplicate_pairs` và `tag_synonyms` (bảng tag đồng nghĩa `from_tag → to_tag` của Stack Overflow). Mỗi bản ghi chỉ giữ một lần, là bản mới nhất trong raw (theo `fetched_at`).
  - Đọc bằng pandas: `pd.read_parquet("data/flat/comments.parquet")`.
  - Nạp được vào Postgres, DuckDB hoặc Spark.
  - Đây là bản phẳng để khám phá, **không phải** data contract. Định dạng có thể đổi.
- **File Excel** có:
  - Thống kê trên **toàn bộ** dữ liệu: số comment và số câu trả lời trên mỗi câu hỏi, độ dài, dấu hiệu chất lượng, comment lộ đáp án, năm đăng, tag, kích thước nhóm trùng.
  - Các mẫu ngẫu nhiên để đọc: cặp trùng đặt cạnh câu gốc, comment lộ đáp án, comment bình thường, câu hỏi. Mẫu dùng seed cố định (`--seed 42`) nên xuất lại vẫn ra đúng mẫu đó.
- `data/` không có trong git. Dữ liệu gửi cho bên làm sạch là file zip của `data/raw/`, gửi qua Drive (D15). File Excel gửi kèm để xem nhanh.

## Model: hai hướng cho cùng một bài toán

Cả hai hướng dùng chung dữ liệu ở trên và nằm trong `src/so_recommender/models/`. Dữ liệu và trọng số của model nằm trong `data/`, không commit.

| | Hướng A: distillation | Hướng B: contrastive |
|---|---|---|
| Code | `src/so_recommender/models/distillation/` | `src/so_recommender/models/contrastive/` |
| Người viết | Hung Tran (nhập từ [NLightBKA/SER](https://github.com/NLightBKA/SER), commit `dd20523`) | Nguyễn Huy |
| Tín hiệu học | Điểm cosine do model thầy `bge-base-en-v1.5` chấm | Link trùng do người dùng Stack Overflow đánh dấu |
| Đánh giá | Spearman, P/R/NDCG@K trên candidate pool | MRR@10, Recall@K trên toàn bộ corpus |
| Notebook Colab | `notebooks/distillation_colab.ipynb` (bản gốc, viết cho repo SER) | `notebooks/model_colab.ipynb` |

Chạy test của cả project:

```bash
uv run --group model --group distillation --group eda pytest
```

### Hướng A

Trên Windows, đặt `PYTHONUTF8=1` trước khi chạy (log và help của hướng A viết bằng tiếng Việt).

Đặt dữ liệu vào `data/distillation/unlabeled/documents.parquet`. Thứ tự chia train/test đã cố định trong `config/distillation/shuffle_order.json` và được kiểm tra theo SHA256 của file này. Cần GPU cho dữ liệu thật.

```bash
uv run --group distillation python -m so_recommender.models.distillation.dataset.make_pairs
uv run --group distillation python -m so_recommender.models.distillation.dataset.score_pairs
uv run --group distillation python -m so_recommender.models.distillation.modeling.train --fp16
uv run --group distillation python -m so_recommender.models.distillation.evaluation.spearman --attempts attempt_01
uv run --group distillation python -m so_recommender.models.distillation.evaluation.evaluate --region test --k 1 5 10 20 --attempts attempt_01
```

### Hướng B

Đọc dữ liệu sạch từ `data/clean/`, tham số ở `config/model.toml`. Các bước và lệnh chạy: [docs/11_model.md](docs/11_model.md).
