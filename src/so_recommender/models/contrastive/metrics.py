"""Ranking metrics per query, and a paired bootstrap for comparing two systems."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

import numpy as np
import pandas as pd


def filtered(ranking: Sequence[int], ignore: Iterable[int]) -> list[int]:
    """The ranking with the ignored posts taken out (they are neither right nor wrong)."""
    skip = set(ignore)
    return [doc for doc in ranking if doc not in skip]


def query_metrics(ranking: Sequence[int], relevant: Iterable[int], ks: Sequence[int]) -> dict:
    """recall@k for each k, MRR@10 and nDCG@10 (binary gains) for one query."""
    rel = set(relevant)
    if not rel:
        raise ValueError("a query needs at least one relevant post")
    hits = [doc in rel for doc in ranking]
    out = {f"recall@{k}": sum(hits[:k]) / len(rel) for k in ks}
    first = next((i for i, hit in enumerate(hits[:10]) if hit), None)
    out["mrr@10"] = 0.0 if first is None else 1.0 / (first + 1)
    dcg = sum(1.0 / math.log2(i + 2) for i, hit in enumerate(hits[:10]) if hit)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(rel), 10)))
    out["ndcg@10"] = dcg / idcg
    return out


def score_rankings(rankings: pd.DataFrame, labels: pd.DataFrame, ks: Sequence[int]) -> pd.DataFrame:
    """One row per query of `labels` with its metrics. A query missing from `rankings` is an
    error: every system must answer the same queries for the comparison to be paired."""
    by_query = rankings.set_index("query_id")["ranked_ids"]
    missing = set(labels["duplicate_id"]) - set(by_query.index)
    if missing:
        raise ValueError(f"{len(missing)} queries have no ranking")
    rows = []
    for qid, rel, ignore in zip(
        labels["duplicate_id"], labels["relevant"], labels["ignore"], strict=True
    ):
        ranking = filtered(list(by_query[qid]), ignore)
        rows.append({"query_id": int(qid), **query_metrics(ranking, rel, ks)})
    return pd.DataFrame(rows)


def paired_bootstrap(a: np.ndarray, b: np.ndarray, samples: int, seed: int) -> dict:
    """Mean of b - a over queries, its 95% percentile interval, and a two-sided p-value
    (share of resampled means on the other side of zero, doubled)."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.shape != b.shape or a.ndim != 1 or len(a) == 0:
        raise ValueError("a and b must be equal-length 1-d arrays")
    diff = b - a
    rng = np.random.default_rng(seed)
    chunks = []
    for start in range(0, samples, 500):  # 500 resamples at a time keeps memory small
        idx = rng.integers(0, len(diff), size=(min(500, samples - start), len(diff)))
        chunks.append(diff[idx].mean(axis=1))
    means = np.concatenate(chunks)
    observed = float(diff.mean())
    if observed >= 0:
        p = 2 * float((means <= 0).mean())
    else:
        p = 2 * float((means >= 0).mean())
    low, high = np.percentile(means, [2.5, 97.5])
    return {
        "mean_diff": observed,
        "ci95_low": float(low),
        "ci95_high": float(high),
        "p_value": min(p, 1.0),
        "n_queries": int(len(diff)),
    }
