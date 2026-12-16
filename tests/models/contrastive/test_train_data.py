import pandas as pd

from so_recommender.models.contrastive.train import build_triples, mine_hard_negatives


def test_mine_hard_negatives_skips_relevant_ignored_and_held():
    labels = pd.DataFrame({"duplicate_id": [1], "relevant": [[10]], "ignore": [[2]]})
    rankings = pd.DataFrame({"query_id": [1], "ranked_ids": [[10, 2, 7, 8, 9]]})
    neg = mine_hard_negatives(rankings, labels, n=2, exclude={7})
    assert neg.at[0, "negatives"] == [8, 9]


def test_build_triples_uses_prefix_and_drops_pairs_without_negatives():
    pairs = pd.DataFrame({"duplicate_id": [1, 3], "original_id": [10, 10]})
    negs = pd.DataFrame({"duplicate_id": [1, 3], "negatives": [[8], []]})
    texts = pd.Series({1: "q", 3: "r", 10: "o", 8: "n"})
    t = build_triples(pairs, negs, texts, "query: ", 1)
    assert t.to_dict("records") == [
        {"anchor": "query: q", "positive": "query: o", "negative_1": "query: n"}
    ]
