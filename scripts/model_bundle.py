"""Pack the model code, config and prepared data into one zip for Google Colab.

python scripts/model_bundle.py [--out data/model_bundle.zip]

Upload the zip to Google Drive and run notebooks/model_colab.ipynb (docs/11_model.md).
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = [
    "src/so_recommender/__init__.py",
    "src/so_recommender/models/__init__.py",
    "config/model.toml",
    "pyproject.toml",
]
DATA = [
    "labels.parquet",
    "pairs_train.parquet",
    "pairs_val.parquet",
    "hard_negatives.parquet",
    "texts.parquet",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/model_bundle.zip")
    args = parser.parse_args()
    out = ROOT / args.out
    files = [ROOT / f for f in CODE]
    files += sorted((ROOT / "src/so_recommender/models/contrastive").glob("*.py"))
    files += [ROOT / "data/model" / f for f in DATA]
    # Rankings already made on the laptop (BM25, zero-shot e5), so Colab does not redo them.
    files += sorted((ROOT / "data/model/rankings").glob("*.parquet"))
    missing = [str(f) for f in files if not f.exists()]
    if missing:
        raise SystemExit(
            f"missing (run `python -m so_recommender.models.contrastive prepare` first): {missing}"
        )
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, f.relative_to(ROOT).as_posix())
    print(f"{out} ({out.stat().st_size / 1e6:.0f} MB, {len(files)} files)")


if __name__ == "__main__":
    main()
