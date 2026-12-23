"""Export corpus vectors of both directions for the web app.

Four indexes, one folder each under [web_index] out_dir:
  huong1_c   Hung's attempt_02 (no comments)      huong1_cm  Hung's attempt_01 (comments)
  huong2_c   direction 2, C, seed 13              huong2_cm  direction 2, C+Cm, seed 13
Each folder holds embeddings.npy (float16, unit length, row i = question_ids[i]) and
question_ids.npy (int64). Vectors already cached by the evaluation are reused; a missing one is
encoded here (needs a GPU to be quick).

Every index is checked before export: a sample of posts is encoded again with the model and the
text format the vectors were made with, and must match them (cosine > 0.99).

usage: uv run python scripts/export_web_index.py [--config config/model.toml]
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from model_compare_hung import _as_list, student_text  # noqa: E402

from so_recommender.models.contrastive.config import load_config  # noqa: E402
from so_recommender.models.contrastive.retrieval import encode  # noqa: E402

CHECK_SAMPLE = 64


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/model.toml")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config(args.config)
    raw = tomllib.loads(Path(args.config).read_text(encoding="utf-8"))
    hung, web = raw["hung"], raw["web_index"]
    seed = web["direction2_seed"]
    out_dir = Path(web["out_dir"])
    emb_dir = cfg.out_dir / "embeddings"

    # Direction 1 reads Hung's own text, in the row order of his documents file.
    docs = pd.read_parquet(hung["documents"], columns=["question_id", "title", "body", "comments"])
    hung_ids = docs["question_id"].to_numpy(dtype=np.int64)

    def hung_texts(with_comments: bool):
        def build(rows: np.ndarray) -> list[str]:
            part = docs.iloc[rows]
            return [
                student_text(t, b, _as_list(c) if with_comments else [], hung["max_words"])
                for t, b, c in zip(part["title"], part["body"], part["comments"], strict=True)
            ]

        return build

    # Direction 2 reads texts.parquet (sorted by question_id), already cut to its token budget.
    texts = pd.read_parquet(
        cfg.out_dir / "texts.parquet", columns=["question_id", "text_c", "text_cm"]
    )
    h2_ids = texts["question_id"].to_numpy(dtype=np.int64)

    def h2_texts(column: str):
        return lambda rows: texts[column].iloc[rows].tolist()

    models_dir = Path(hung["models_dir"])
    specs = [
        {
            "name": "huong1_c",
            "model": models_dir / "attempt_02_c",
            "cache": emb_dir / "hung__model-attempt_02_c__text-c.npy",
            "ids": hung_ids,
            "texts": hung_texts(False),
            "prefix": hung["prefix"],
            "max_seq_length": hung["max_seq_length"],
        },
        {
            "name": "huong1_cm",
            "model": models_dir / "attempt_01_cm",
            "cache": emb_dir / "hung__model-attempt_01_cm__text-cm.npy",
            "ids": hung_ids,
            "texts": hung_texts(True),
            "prefix": hung["prefix"],
            "max_seq_length": hung["max_seq_length"],
        },
        {
            "name": "huong2_c",
            "model": cfg.models_dir / f"e5_ft__c__s{seed}",
            "cache": emb_dir / f"e5_ft_s{seed}__model-c__text-c.npy",
            "ids": h2_ids,
            "texts": h2_texts("text_c"),
            "prefix": cfg.encoder["prefix"],
            "max_seq_length": cfg.encoder["max_seq_length"],
        },
        {
            "name": "huong2_cm",
            "model": cfg.models_dir / f"e5_ft__cm__s{seed}",
            "cache": emb_dir / f"e5_ft_s{seed}__model-cm__text-cm.npy",
            "ids": h2_ids,
            "texts": h2_texts("text_cm"),
            "prefix": cfg.encoder["prefix"],
            "max_seq_length": cfg.encoder["max_seq_length"],
        },
    ]

    from sentence_transformers import SentenceTransformer

    rng = np.random.default_rng(0)
    manifest = {}
    for spec in specs:
        model = SentenceTransformer(str(spec["model"]))
        model.max_seq_length = spec["max_seq_length"]
        if model.device.type == "cuda":
            model.half()
        n = len(spec["ids"])
        if spec["cache"].exists():
            emb = np.load(spec["cache"])
        else:
            print(f"{spec['name']}: encoding {n} posts", flush=True)
            emb = encode(model, spec["texts"](np.arange(n)), spec["prefix"], 128)
            np.save(spec["cache"], emb)
        if emb.shape[0] != n:
            raise ValueError(f"{spec['name']}: {emb.shape[0]} vectors for {n} ids")

        rows = rng.choice(n, CHECK_SAMPLE, replace=False)
        again = encode(model, spec["texts"](rows), spec["prefix"], 32).astype(np.float32)
        cos = (again * emb[rows].astype(np.float32)).sum(axis=1)
        if cos.min() < 0.99:
            raise ValueError(f"{spec['name']}: stored vectors do not match the model ({cos.min()})")

        folder = out_dir / spec["name"]
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "embeddings.npy", emb.astype(np.float16))
        np.save(folder / "question_ids.npy", spec["ids"])
        manifest[spec["name"]] = {
            "rows": int(n),
            "dim": int(emb.shape[1]),
            "dtype": "float16",
            "model_dir": spec["model"].as_posix(),
            "max_seq_length": spec["max_seq_length"],
            "prefix": spec["prefix"],
            "check_min_cosine": round(float(cos.min()), 4),
        }
        print(f"{spec['name']}: {n} x {emb.shape[1]}, check min cosine {cos.min():.4f}", flush=True)
        del model

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
