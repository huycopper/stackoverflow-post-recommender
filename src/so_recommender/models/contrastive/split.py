"""Relevance labels and the train/val/test split, from the duplicate links in data/clean.

A query is a question closed as a duplicate; its relevant posts are the originals it was closed
against. Queries are split by closing date (oldest to train, newest to test), because one group
of linked duplicates holds over half of all pairs, so a split by group is not possible (D19).
"""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.dataset as ds

SPLITS = ("train", "val", "test")


def load_duplicate_pairs(clean_dir: Path) -> pd.DataFrame:
    """Duplicate -> original links with both posts in the clean data, one row per link."""
    table = ds.dataset(clean_dir / "duplicate_pairs.parquet").to_table(
        columns=["duplicate_id", "original_id", "closed_date", "both_in_clean"]
    )
    pairs = table.to_pandas()
    pairs = pairs[pairs["both_in_clean"]].drop(columns="both_in_clean")
    return pairs.drop_duplicates(["duplicate_id", "original_id"]).reset_index(drop=True)


def closing_dates(pairs: pd.DataFrame) -> pd.Series:
    """Closing date of each duplicate question (the earliest, if listed more than once)."""
    return pairs.groupby("duplicate_id")["closed_date"].min()


def temporal_split(pairs: pd.DataFrame, val_frac: float, test_frac: float) -> pd.DataFrame:
    """One row per query: duplicate_id, closed_date, split.

    Queries are ordered by closing date (ties by id) and cut into train | val | test.
    """
    if not 0 <= val_frac < 1 or not 0 < test_frac < 1 or val_frac + test_frac >= 1:
        raise ValueError("val_frac and test_frac must be fractions that sum to less than 1")
    queries = closing_dates(pairs).rename("closed_date").reset_index()
    queries = queries.sort_values(["closed_date", "duplicate_id"]).reset_index(drop=True)
    n = len(queries)
    n_test = math.ceil(n * test_frac)
    n_val = math.ceil(n * val_frac)
    split = ["train"] * (n - n_test - n_val) + ["val"] * n_val + ["test"] * n_test
    queries["split"] = split
    return queries


def neighbours(pairs: pd.DataFrame) -> dict[int, set[int]]:
    """Undirected duplicate links: post id -> ids it is linked to."""
    graph: dict[int, set[int]] = defaultdict(set)
    for dup, orig in zip(pairs["duplicate_id"], pairs["original_id"], strict=True):
        graph[int(dup)].add(int(orig))
        graph[int(orig)].add(int(dup))
    return graph


def build_labels(pairs: pd.DataFrame, queries: pd.DataFrame) -> pd.DataFrame:
    """One row per query: duplicate_id, split, closed_date, relevant, ignore.

    relevant: the originals the query was closed against.
    ignore: other posts one link away from the query or its originals (other duplicates of the
    same original, the original's own original). They are near-certainly the same question but
    nobody marked them for this query, so rankings are scored with them removed rather than
    counted as wrong (the "filtered" setting).
    """
    graph = neighbours(pairs)
    relevant = pairs.groupby("duplicate_id")["original_id"].apply(lambda s: sorted(set(s)))
    rows = []
    for qid, closed, split in zip(
        queries["duplicate_id"], queries["closed_date"], queries["split"], strict=True
    ):
        rel = set(relevant[qid])
        near = set(graph[qid])
        for orig in rel:
            near |= graph[orig]
        ignore = sorted(near - rel - {int(qid)})
        rows.append((int(qid), split, closed, sorted(rel), ignore))
    columns = ["duplicate_id", "split", "closed_date", "relevant", "ignore"]
    return pd.DataFrame(rows, columns=columns)


def training_pairs(pairs: pd.DataFrame, labels: pd.DataFrame, split: str) -> pd.DataFrame:
    """Links usable for training (split="train") or model selection (split="val").

    A link is dropped if either end is a query of a later split: those posts stand for new
    questions the model must not have seen.
    """
    order = {name: i for i, name in enumerate(SPLITS)}
    query_split = labels.set_index("duplicate_id")["split"]
    later = set(query_split[query_split.map(order) > order[split]].index)
    mine = set(query_split[query_split == split].index)
    keep = pairs["duplicate_id"].isin(mine) & ~pairs["original_id"].isin(later)
    return pairs.loc[keep, ["duplicate_id", "original_id"]].reset_index(drop=True)


def split_stats(pairs: pd.DataFrame, labels: pd.DataFrame, train: pd.DataFrame) -> dict[str, Any]:
    seen = set(train["duplicate_id"]) | set(train["original_id"])
    stats: dict[str, Any] = {"pairs": int(len(pairs)), "queries": int(len(labels))}
    for name in SPLITS:
        part = labels[labels["split"] == name]
        entry = {
            "queries": int(len(part)),
            "closed_from": str(part["closed_date"].min()),
            "closed_to": str(part["closed_date"].max()),
            "links": int(part["relevant"].map(len).sum()),
        }
        if name != "train":
            seen_any = part["relevant"].map(lambda rel: any(r in seen for r in rel))
            entry["queries_with_original_seen_in_train"] = int(seen_any.sum())
        stats[name] = entry
    stats["train_pairs_used"] = int(len(train))
    return stats


def write_split(out_dir: Path, labels: pd.DataFrame, train: pd.DataFrame, val: pd.DataFrame):
    out_dir.mkdir(parents=True, exist_ok=True)
    labels.to_parquet(out_dir / "labels.parquet", index=False)
    train.to_parquet(out_dir / "pairs_train.parquet", index=False)
    val.to_parquet(out_dir / "pairs_val.parquet", index=False)
