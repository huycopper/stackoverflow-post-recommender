import numpy as np
import pytest

from so_recommender.models.contrastive.retrieval import bm25_rank, dense_rank
from so_recommender.models.contrastive.text import sides


def test_sides():
    assert sides("cm") == ("cm", "cm")
    assert sides("cmq") == ("cm", "c")
    assert sides("cmd") == ("c", "cm")
    with pytest.raises(ValueError):
        sides("nope")


def test_bm25_never_returns_the_query_and_uses_query_texts():
    ids = [1, 2, 3]
    docs = ["pandas dataframe select rows", "numpy array reshape", "pandas select rows filter"]
    r = bm25_rank(ids, docs, [1], depth=2).set_index("query_id")
    assert 1 not in r.at[1, "ranked_ids"] and r.at[1, "ranked_ids"][0] == 3
    queries = ["numpy reshape", "x", "y"]
    r = bm25_rank(ids, docs, [1], depth=1, query_texts=queries).set_index("query_id")
    assert r.at[1, "ranked_ids"] == [2]


def test_dense_rank_with_separate_query_vectors():
    docs = np.array([[1, 0], [0, 1], [0.9, 0.1]], dtype=np.float16)
    r = dense_rank([1, 2, 3], docs, [1], depth=2).set_index("query_id")
    assert r.at[1, "ranked_ids"] == [3, 2]
    q = np.array([[0, 1], [0, 1], [0, 1]], dtype=np.float16)
    r = dense_rank([1, 2, 3], docs, [1], depth=1, query_emb=q).set_index("query_id")
    assert r.at[1, "ranked_ids"] == [2]
