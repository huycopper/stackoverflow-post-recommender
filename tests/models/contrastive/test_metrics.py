import math

import numpy as np
import pandas as pd
import pytest

from so_recommender.models.contrastive.metrics import (
    filtered,
    paired_bootstrap,
    query_metrics,
    score_rankings,
)


def test_query_metrics_single_relevant():
    m = query_metrics([5, 7, 9], [7], ks=[1, 2])
    assert m["recall@1"] == 0 and m["recall@2"] == 1
    assert m["mrr@10"] == 0.5
    assert m["ndcg@10"] == pytest.approx(1 / math.log2(3))


def test_query_metrics_two_relevant_and_miss():
    m = query_metrics([1, 2, 3], [3, 4], ks=[3])
    assert m["recall@3"] == 0.5
    assert query_metrics([1, 2], [9], ks=[2])["mrr@10"] == 0


def test_filtered_removes_ignored():
    assert filtered([1, 2, 3, 4], [2, 4]) == [1, 3]


def test_score_rankings_uses_ignore_and_requires_all_queries():
    labels = pd.DataFrame({"duplicate_id": [1], "relevant": [[10]], "ignore": [[2]]})
    rankings = pd.DataFrame({"query_id": [1], "ranked_ids": [[2, 10]], "scores": [[1.0, 0.9]]})
    assert score_rankings(rankings, labels, [1]).at[0, "recall@1"] == 1
    with pytest.raises(ValueError):
        score_rankings(rankings.iloc[0:0], labels, [1])


def test_paired_bootstrap_detects_clear_gain_and_no_gain():
    rng = np.random.default_rng(0)
    a = rng.random(500)
    res = paired_bootstrap(a, a + 0.1, samples=2000, seed=0)
    assert res["mean_diff"] == pytest.approx(0.1)
    assert res["ci95_low"] > 0 and res["p_value"] < 0.01
    same = paired_bootstrap(a, a, samples=500, seed=0)
    assert same["mean_diff"] == 0 and same["p_value"] == 1.0
