"""Fine-tune the encoder on (duplicate, original, hard negative) triples of the train split.

Loss: multiple negatives ranking (in-batch negatives plus one BM25 hard negative per pair),
computed with GradCache so a batch of 64 fits in GPU memory. The
batch sampler keeps any text from appearing twice in a batch, so two duplicates of the same
original never serve as each other's negatives. The checkpoint with the best MRR@10 on the val
split is kept.

Both configurations use the same pairs, the same hard negatives (mined with BM25 on C), the same
hyperparameters and seeds; only the text column differs.
"""

from __future__ import annotations

import json
import random
import shutil
from pathlib import Path

import pandas as pd

from .config import ModelConfig
from .text import text_column


def mine_hard_negatives(
    rankings: pd.DataFrame, labels: pd.DataFrame, n: int, exclude: set[int]
) -> pd.DataFrame:
    """duplicate_id -> the first n posts of its BM25 ranking that are not relevant, not in its
    ignore list and not in `exclude` (queries of val and test)."""
    lab = labels.set_index("duplicate_id")
    rows = []
    for qid, ranked in zip(rankings["query_id"], rankings["ranked_ids"], strict=True):
        skip = set(lab.at[qid, "relevant"]) | set(lab.at[qid, "ignore"]) | exclude
        picked = [int(d) for d in ranked if d not in skip][:n]
        rows.append((int(qid), picked))
    return pd.DataFrame(rows, columns=["duplicate_id", "negatives"])


def build_triples(
    pairs: pd.DataFrame, negatives: pd.DataFrame, texts: pd.Series, prefix: str, n_neg: int
) -> pd.DataFrame:
    """anchor, positive, negative_1..n_neg. Pairs without enough negatives are left out."""
    neg = negatives.set_index("duplicate_id")["negatives"]
    rows = []
    for dup, orig in zip(pairs["duplicate_id"], pairs["original_id"], strict=True):
        picked = list(neg.get(dup, []))[:n_neg]
        if len(picked) < n_neg:
            continue
        rows.append(
            [prefix + texts[dup], prefix + texts[orig]] + [prefix + texts[n] for n in picked]
        )
    columns = ["anchor", "positive"] + [f"negative_{i + 1}" for i in range(n_neg)]
    return pd.DataFrame(rows, columns=columns)


def val_evaluator(cfg: ModelConfig, labels: pd.DataFrame, texts: pd.Series, prefix: str):
    """Val queries (a fixed sample) against their originals plus fixed random distractors."""
    from sentence_transformers.evaluation import InformationRetrievalEvaluator

    val = labels[labels["split"] == "val"]
    n_queries = cfg.train.get("val_queries", 2000)
    n_distractors = cfg.train.get("val_distractors", 30000)
    val = val.sample(min(n_queries, len(val)), random_state=0)
    held = set(labels.loc[labels["split"] != "train", "duplicate_id"])
    near = set().union(*val["ignore"]) | held
    relevant = set().union(*val["relevant"])
    pool = [i for i in texts.index if i not in near and i not in relevant]
    distractors = random.Random(0).sample(pool, min(n_distractors, len(pool)))
    corpus_ids = sorted(relevant | set(distractors))
    return InformationRetrievalEvaluator(
        queries={str(q): prefix + texts[q] for q in val["duplicate_id"]},
        corpus={str(c): prefix + texts[c] for c in corpus_ids},
        relevant_docs={
            str(q): {str(r) for r in rel}
            for q, rel in zip(val["duplicate_id"], val["relevant"], strict=True)
        },
        mrr_at_k=[10],
        ndcg_at_k=[10],
        accuracy_at_k=[1, 10],
        precision_recall_at_k=[10],
        map_at_k=[10],
        name="val",
        show_progress_bar=False,
        batch_size=cfg.encoder["batch_size"],
    )


def train(cfg: ModelConfig, variant: str, seed: int, system: str = "e5_ft") -> Path:
    import torch
    from datasets import Dataset
    from sentence_transformers import (
        SentenceTransformer,
        SentenceTransformerTrainer,
        SentenceTransformerTrainingArguments,
        losses,
    )
    from sentence_transformers.training_args import BatchSamplers

    out = cfg.out_dir
    labels = pd.read_parquet(out / "labels.parquet")
    pairs = pd.read_parquet(out / "pairs_train.parquet")
    negatives = pd.read_parquet(out / "hard_negatives.parquet")
    texts = pd.read_parquet(out / "texts.parquet", columns=["question_id", text_column(variant)])
    texts = texts.set_index("question_id")[text_column(variant)]
    prefix = cfg.encoder["prefix"]
    tc = cfg.train

    triples = build_triples(pairs, negatives, texts, prefix, tc["hard_negatives"])
    if not tc.get("use_hard_negatives", True):
        # Same pairs as the main runs, so only the hard negative itself is taken away.
        triples = triples[["anchor", "positive"]]
    model = SentenceTransformer(cfg.encoder["base_model"])
    model.max_seq_length = cfg.encoder["max_seq_length"]
    name = f"{system}__{variant}__s{seed}"
    run_dir = cfg.models_dir / name
    ckpt_dir = cfg.out_dir / "checkpoints" / name
    args = SentenceTransformerTrainingArguments(
        output_dir=str(ckpt_dir),
        num_train_epochs=tc["epochs"],
        per_device_train_batch_size=tc["batch_size"],
        learning_rate=tc["learning_rate"],
        warmup_ratio=tc["warmup_ratio"],
        fp16=torch.cuda.is_available(),
        batch_sampler=BatchSamplers.NO_DUPLICATES,
        eval_strategy="steps",
        eval_steps=tc["eval_steps"],
        save_strategy="steps",
        save_steps=tc["eval_steps"],
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_val_cosine_mrr@10",
        greater_is_better=True,
        logging_steps=50,
        seed=seed,
        data_seed=seed,
        report_to="none",
    )
    trainer = SentenceTransformerTrainer(
        model=model,
        args=args,
        train_dataset=Dataset.from_pandas(triples, preserve_index=False),
        # GradCache: the loss still sees all batch_size pairs (same in-batch negatives as a
        # plain batch), but activations are computed mini_batch_size at a time. A plain batch of
        # 64 triples of 512 tokens ran out of memory on a 15 GB T4.
        loss=losses.CachedMultipleNegativesRankingLoss(
            model, scale=tc.get("scale", 20.0), mini_batch_size=tc.get("mini_batch_size", 16)
        ),
        evaluator=val_evaluator(cfg, labels, texts, prefix),
    )
    # After a Colab disconnect the same command picks up from the last saved checkpoint.
    resume = ckpt_dir.exists() and any(ckpt_dir.glob("checkpoint-*"))
    trainer.train(resume_from_checkpoint=resume or None)
    model.save(str(run_dir))
    log = {
        "system": system,
        "base_model": cfg.encoder["base_model"],
        "scale": tc.get("scale", 20.0),
        "hard_negatives": tc["hard_negatives"] if tc.get("use_hard_negatives", True) else 0,
        "variant": variant,
        "seed": seed,
        "triples": len(triples),
        "best_checkpoint": trainer.state.best_model_checkpoint,
        "best_val_mrr@10": trainer.state.best_metric,
        "log_history": trainer.state.log_history,
    }
    shutil.rmtree(ckpt_dir, ignore_errors=True)  # ~0.8 GB per run; the best model is saved
    (run_dir / "train_log.json").write_text(
        json.dumps(log, indent=2, default=str), encoding="utf-8"
    )
    return run_dir
