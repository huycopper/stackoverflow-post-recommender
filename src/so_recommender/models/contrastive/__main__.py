"""python -m so_recommender.models.contrastive <command> [--config config/model.toml]

prepare                      split, labels, texts, BM25 hard negatives
snapshot                     document text with comments cut at the test start (time check)
bm25                         BM25 rankings for val and test, every variant
dense --system NAME --model PATH_OR_NAME [--variants ...]
                             rankings with an encoder; {variant} in PATH is replaced
train --variant c --seed 13  fine-tune the encoder
                             train and dense take --experiment NAME ([experiments] in the config)
report [--split test]        metrics tables and C vs C+Cm comparisons
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time

import pandas as pd

from .config import ModelConfig, load_config, with_experiment
from .text import ALL_VARIANTS, MIXED, VARIANTS, sides, text_column

log = logging.getLogger("so_recommender.models.contrastive")


def _load_texts(cfg: ModelConfig, variant: str) -> pd.DataFrame:
    columns = ["question_id", text_column(variant)]
    return pd.read_parquet(cfg.out_dir / "texts.parquet", columns=columns)


def _queries(cfg: ModelConfig, splits: list[str]) -> list[int]:
    labels = pd.read_parquet(cfg.out_dir / "labels.parquet", columns=["duplicate_id", "split"])
    return labels.loc[labels["split"].isin(splits), "duplicate_id"].astype(int).tolist()


def _save(ranking: pd.DataFrame, cfg: ModelConfig, system: str, variant: str, splits: list[str]):
    labels = pd.read_parquet(cfg.out_dir / "labels.parquet", columns=["duplicate_id", "split"])
    split_of = labels.set_index("duplicate_id")["split"]
    cfg.rankings_dir.mkdir(parents=True, exist_ok=True)
    for split in splits:
        part = ranking[ranking["query_id"].map(split_of) == split]
        part.to_parquet(cfg.rankings_dir / f"{system}__{variant}__{split}.parquet", index=False)


def cmd_prepare(cfg: ModelConfig, args) -> None:
    from transformers import AutoTokenizer

    from . import split as sp
    from . import text as tx
    from .retrieval import bm25_rank
    from .train import mine_hard_negatives

    stats: dict = {}
    pairs = sp.load_duplicate_pairs(cfg.clean_dir)
    queries = sp.temporal_split(pairs, cfg.split["val_frac"], cfg.split["test_frac"])
    labels = sp.build_labels(pairs, queries)
    train_pairs = sp.training_pairs(pairs, labels, "train")
    val_pairs = sp.training_pairs(pairs, labels, "val")
    sp.write_split(cfg.out_dir, labels, train_pairs, val_pairs)
    stats["split"] = sp.split_stats(pairs, labels, train_pairs)
    stats["split"]["val_pairs_used"] = int(len(val_pairs))
    log.info("split: %s", json.dumps(stats["split"]))

    tokenizer = AutoTokenizer.from_pretrained(cfg.text["tokenizer"])
    questions = tx.load_questions(cfg.clean_dir, cfg.text["include_code"])
    comments = tx.load_comments(cfg.clean_dir, tx.all_closing_dates(cfg.clean_dir))
    texts = tx.build_texts(
        questions, comments, tokenizer, cfg.text["content_tokens"], cfg.text["comment_tokens"]
    )
    texts.to_parquet(cfg.out_dir / "texts.parquet", index=False)
    stats["texts"] = tx.text_stats(texts, comments)
    q_comments = comments[comments["question_id"].isin(set(labels["duplicate_id"]))]
    stats["texts"]["comments_on_queries"] = int(len(q_comments))
    stats["texts"]["comments_on_queries_dropped_after_closure"] = int(
        q_comments["written_after_closure"].sum()
    )
    log.info("texts: %s", json.dumps(stats["texts"]))

    # Hard negatives for training come from BM25 on C, the same for both configurations.
    train_ids = labels.loc[labels["split"] == "train", "duplicate_id"].astype(int).tolist()
    ranking = bm25_rank(
        texts["question_id"].tolist(),
        texts["text_c"].tolist(),
        train_ids,
        depth=cfg.train["hard_negative_depth"],
    )
    held = set(labels.loc[labels["split"] != "train", "duplicate_id"].astype(int))
    negatives = mine_hard_negatives(ranking, labels, cfg.train["hard_negatives"], held)
    negatives.to_parquet(cfg.out_dir / "hard_negatives.parquet", index=False)
    stats["hard_negatives"] = {
        "train_queries": len(train_ids),
        "with_enough": int((negatives["negatives"].map(len) >= cfg.train["hard_negatives"]).sum()),
    }
    cfg.reports_dir.mkdir(parents=True, exist_ok=True)
    (cfg.reports_dir / "prepare_stats.json").write_text(
        json.dumps(stats, indent=2, default=str), encoding="utf-8"
    )
    print(json.dumps(stats, indent=2, default=str))


def cmd_bm25(cfg: ModelConfig, args) -> None:
    from .retrieval import bm25_rank

    query_ids = _queries(cfg, args.splits)
    for variant in args.variants:
        t0 = time.time()
        q_side, d_side = sides(variant)
        texts = pd.read_parquet(
            cfg.out_dir / "texts.parquet",
            columns=["question_id", *dict.fromkeys([text_column(d_side), text_column(q_side)])],
        )
        ranking = bm25_rank(
            texts["question_id"].tolist(),
            texts[text_column(d_side)].tolist(),
            query_ids,
            depth=cfg.eval["depth"],
            query_texts=texts[text_column(q_side)].tolist(),
        )
        _save(ranking, cfg, "bm25", variant, args.splits)
        log.info("bm25 %s: %d queries in %.0fs", variant, len(query_ids), time.time() - t0)


def cmd_dense(cfg: ModelConfig, args) -> None:
    import numpy as np
    from sentence_transformers import SentenceTransformer

    from .retrieval import dense_rank, encode

    query_ids = _queries(cfg, args.splits)
    model_path = args.model or cfg.encoder["base_model"]
    emb_dir = cfg.out_dir / "embeddings"
    # Mixed variants need the vectors of both sides, so those are cached on disk too.
    keep = args.keep_embeddings or any(v in MIXED for v in args.variants)
    models: dict[str, SentenceTransformer] = {}

    def embeddings(text_variant: str, model_variant: str) -> tuple[list[int], np.ndarray]:
        # One model for every variant (zero-shot) or one per variant (fine-tuned): the cache key
        # names the model as well as the text, so vectors of different models never mix.
        model_key = model_variant if "{variant}" in model_path else "base"
        cache = emb_dir / f"{args.system}__model-{model_key}__text-{text_variant}.npy"
        texts = _load_texts(cfg, text_variant)
        ids = texts["question_id"].tolist()
        if cache.exists():
            return ids, np.load(cache)
        path = model_path.replace("{variant}", model_variant)
        if path not in models:
            model = SentenceTransformer(path)
            model.max_seq_length = cfg.encoder["max_seq_length"]
            if model.device.type == "cuda":
                model.half()  # encoding only: fp16 halves memory and time, ranks barely change
            models.clear()
            models[path] = model
        emb = encode(
            models[path],
            texts[text_column(text_variant)].tolist(),
            cfg.encoder["prefix"],
            cfg.encoder["batch_size"],
        )
        if keep:
            emb_dir.mkdir(parents=True, exist_ok=True)
            np.save(cache, emb)
        return ids, emb

    for variant in args.variants:
        t0 = time.time()
        q_side, d_side = sides(variant)
        # A mixed variant is scored with the model trained on C+Cm (the one that saw comments).
        model_variant = "cm" if variant in MIXED else variant
        ids, doc_emb = embeddings(d_side, model_variant)
        query_emb = None
        if q_side != d_side:
            _, query_emb = embeddings(q_side, model_variant)
        ranking = dense_rank(ids, doc_emb, query_ids, cfg.eval["depth"], query_emb=query_emb)
        _save(ranking, cfg, args.system, variant, args.splits)
        log.info(
            "%s %s: %d queries in %.0fs", args.system, variant, len(query_ids), time.time() - t0
        )


def cmd_train(cfg: ModelConfig, args) -> None:
    from .train import train

    print(train(cfg, args.variant, args.seed, args.experiment or "e5_ft"))


def snapshot_cutoff(cfg: ModelConfig) -> pd.Timestamp:
    """Start of the test period: the earliest closing date of a test query."""
    labels = pd.read_parquet(cfg.out_dir / "labels.parquet", columns=["split", "closed_date"])
    return labels.loc[labels["split"] == "test", "closed_date"].min()


def cmd_snapshot(cfg: ModelConfig, args) -> None:
    """Add text_cm_docsnap to texts.parquet: C+Cm with only comments written before the test
    period starts, used as document text to check how much C+Cm owes to later comments."""
    from transformers import AutoTokenizer

    from . import text as tx

    cutoff = snapshot_cutoff(cfg)
    path = cfg.out_dir / "texts.parquet"
    texts = pd.read_parquet(path)
    comments = tx.load_comments(cfg.clean_dir, tx.all_closing_dates(cfg.clean_dir))
    tokenizer = AutoTokenizer.from_pretrained(cfg.text["tokenizer"])
    column = tx.text_column(tx.DOC_SNAPSHOT)
    texts[column] = tx.snapshot_text(texts, comments, cutoff, tokenizer, cfg.text["comment_tokens"])
    texts.to_parquet(path, index=False)

    labels = pd.read_parquet(cfg.out_dir / "labels.parquet")
    test_ids = labels.loc[labels["split"] == "test", "duplicate_id"]
    asked = tx.creation_dates(cfg.clean_dir)
    used = comments[~comments["written_after_closure"]]
    stats = {
        "cutoff": str(cutoff),
        "comments_used_in_cm": int(len(used)),
        "comments_written_after_cutoff": int((used["creation_date"] >= cutoff).sum()),
        "questions_where_docsnap_differs_from_cm": int((texts[column] != texts["text_cm"]).sum()),
        "test_queries": int(len(test_ids)),
        "test_queries_asked_after_cutoff": int((test_ids.map(asked) >= cutoff).sum()),
    }
    cfg.reports_dir.mkdir(parents=True, exist_ok=True)
    (cfg.reports_dir / "snapshot_stats.json").write_text(
        json.dumps(stats, indent=2), encoding="utf-8"
    )
    print(json.dumps(stats, indent=2))


def cmd_report(cfg: ModelConfig, args) -> None:
    from .report import build_report

    print(json.dumps(build_report(cfg, args.split), indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m so_recommender.models.contrastive")
    parser.add_argument("--config", default="config/model.toml")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare")
    sub.add_parser("snapshot")
    p = sub.add_parser("bm25")
    p.add_argument("--variants", nargs="+", default=list(ALL_VARIANTS), choices=ALL_VARIANTS)
    p.add_argument("--splits", nargs="+", default=["val", "test"])
    p = sub.add_parser("dense")
    p.add_argument("--system", required=True)
    p.add_argument("--model", help="default: the base model of the config or experiment")
    p.add_argument("--experiment")
    p.add_argument("--variants", nargs="+", default=list(ALL_VARIANTS), choices=ALL_VARIANTS)
    p.add_argument("--splits", nargs="+", default=["val", "test"])
    p.add_argument("--keep-embeddings", action="store_true")
    p = sub.add_parser("train")
    p.add_argument("--variant", required=True, choices=VARIANTS)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--experiment")
    p = sub.add_parser("report")
    p.add_argument("--split", default="test")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(args.config)
    if getattr(args, "experiment", None):
        cfg = with_experiment(cfg, args.experiment)
    {
        "prepare": cmd_prepare,
        "snapshot": cmd_snapshot,
        "bm25": cmd_bm25,
        "dense": cmd_dense,
        "train": cmd_train,
        "report": cmd_report,
    }[args.command](cfg, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
