from pathlib import Path

ROOT       = Path(__file__).resolve().parents[4]  # Project root
DATA_DIR   = ROOT / "data" / "distillation"
RAW_PATH     = DATA_DIR / "unlabeled" / "documents.parquet"
ORDER_PATH   = ROOT / "config" / "distillation" / "shuffle_order.json"
LABELED_PATH = DATA_DIR / "labeled.parquet"                   # File duy nhất lưu toàn bộ cặp (có cột region)
OUTPUT_DIR = DATA_DIR / "output"

SEED         = 42                                    # Seed cố định để tái lập kết quả
HOLDOUT_FRAC = 0.1                                   # Tỷ lệ vùng TEST ở cuối thứ tự đã shuffle

BASE_MODEL    = "intfloat/multilingual-e5-small"  # Bi-encoder student & dense retriever ban đầu
TEACHER_MODEL = "BAAI/bge-base-en-v1.5"           # Bi-encoder teacher (768-dim, ~109M) chấm điểm cặp
E5_PREFIX     = "query: "                         # Prefix thống nhất cho mọi input đưa vào e5

MAX_WORDS      = 256                              # Số từ tối đa khi cắt văn bản cho teacher và student
MAX_SEQ_LENGTH = 256                              # Độ dài token tối đa của student model

# Số cặp sinh ra cho mỗi query theo từng nguồn (xem src/dataset/make_pairs.py)
N_DENSE, N_DENSE_MID, N_TAG, N_RANDOM, N_FAR = 10, 5, 5, 5, 5
DENSE_MID_RANGE = (10, 50)                        # Khoảng rank [10, 50) của dense retrieval cho cặp trung bình
TAG_MAX_DF_FRAC = 0.01                            # Ngưỡng tag hiếm: df <= max(10, 1% kích thước pool)

EMBED_BATCH      = 128                            # Batch size khi encode bằng e5
TEACHER_BATCH    = 128                            # Batch size khi chấm điểm bằng teacher model
MAKE_CHUNK_SIZE  = 50_000                         # Số query mỗi lô khi lưu checkpoint ở make_pairs
SCORE_CHUNK_SIZE = 100_000                        # Số cặp mỗi lô khi lưu checkpoint ở score_pairs
