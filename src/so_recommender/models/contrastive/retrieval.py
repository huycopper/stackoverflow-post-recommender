"""Rank the whole corpus for each query, with BM25 or a dense encoder.

A ranking is a DataFrame: query_id, ranked_ids (list of post ids, best first), scores. The
query's own post is never in its ranking.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


def _drop_self(
    query_ids: Sequence[int],
    doc_ids: np.ndarray,
    top_idx: np.ndarray,
    top_scores: np.ndarray,
    depth: int,
) -> pd.DataFrame:
    rows = []
    for qid, idx, sc in zip(query_ids, top_idx, top_scores, strict=True):
        ids = doc_ids[idx]
        keep = ids != qid
        rows.append((int(qid), ids[keep][:depth].tolist(), sc[keep][:depth].astype("float32")))
    return pd.DataFrame(rows, columns=["query_id", "ranked_ids", "scores"])


def bm25_rank(
    doc_ids: Sequence[int],
    doc_texts: Sequence[str],
    query_ids: Sequence[int],
    depth: int,
    k1: float = 1.5,
    b: float = 0.75,
    query_texts: Sequence[str] | None = None,
) -> pd.DataFrame:
    """BM25 (Lucene variant, English stopwords, lower-case word tokens) over all documents.
    Queries are documents of the corpus, looked up by id; their text comes from query_texts
    (aligned with doc_ids) when given, else from doc_texts."""
    import bm25s

    doc_ids = np.asarray(doc_ids)
    position = {int(d): i for i, d in enumerate(doc_ids)}
    retriever = bm25s.BM25(k1=k1, b=b)
    retriever.index(
        bm25s.tokenize(list(doc_texts), stopwords="en", show_progress=False), show_progress=False
    )
    source = doc_texts if query_texts is None else query_texts
    q_texts = [source[position[int(q)]] for q in query_ids]
    q_tokens = bm25s.tokenize(q_texts, stopwords="en", return_ids=False, show_progress=False)
    top_idx, top_scores = retriever.retrieve(
        q_tokens, k=depth + 1, show_progress=False, n_threads=-1
    )
    return _drop_self(query_ids, doc_ids, top_idx, top_scores, depth)


def encode(model, texts: Sequence[str], prefix: str, batch_size: int) -> np.ndarray:
    """Unit-length embeddings as float16 (cosine = dot product)."""
    emb = model.encode(
        [prefix + t for t in texts],
        batch_size=batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=True,
    )
    return emb.astype(np.float16)


def dense_rank(
    doc_ids: Sequence[int],
    doc_emb: np.ndarray,
    query_ids: Sequence[int],
    depth: int,
    chunk: int = 1024,
    query_emb: np.ndarray | None = None,
) -> pd.DataFrame:
    """Exact cosine search over all documents (GPU if available). Query vectors come from
    query_emb (rows aligned with doc_ids) when given, else from doc_emb."""
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    doc_ids = np.asarray(doc_ids)
    position = {int(d): i for i, d in enumerate(doc_ids)}
    docs = torch.from_numpy(doc_emb).to(device=device, dtype=dtype)
    q_pos = np.array([position[int(q)] for q in query_ids])
    queries = (
        docs if query_emb is None else torch.from_numpy(query_emb).to(device=device, dtype=dtype)
    )
    idx_parts, score_parts = [], []
    for start in range(0, len(q_pos), chunk):
        q = queries[torch.from_numpy(q_pos[start : start + chunk]).to(device)]
        scores, idx = torch.topk(q @ docs.T, k=depth + 1, dim=1)
        idx_parts.append(idx.cpu().numpy())
        score_parts.append(scores.float().cpu().numpy())
    return _drop_self(
        query_ids, doc_ids, np.concatenate(idx_parts), np.concatenate(score_parts), depth
    )
