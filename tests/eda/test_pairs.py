import pandas as pd
import pytest

pytest.importorskip("sklearn")

from so_recommender.eda.pairs import (  # noqa: E402
    bucket_labels,
    concentration,
    gap_years,
    load_pairs,
    shared_share,
    shared_words,
    shuffled_pairs,
    title_words,
)


def _pairs(rows):
    return pd.DataFrame(rows, columns=["duplicate_id", "original_id"])


def test_load_pairs_keeps_usable_links_once(tmp_path):
    closed = pd.Timestamp("2020-01-01", tz="UTC")
    pd.DataFrame(
        {
            "duplicate_id": [1, 1, 2],
            "original_id": [10, 10, 11],
            "closed_date": [closed] * 3,
            "both_in_clean": [True, True, False],
        }
    ).to_parquet(tmp_path / "duplicate_pairs.parquet")
    pairs = load_pairs(tmp_path)
    assert pairs[["duplicate_id", "original_id"]].values.tolist() == [[1, 10]]


def test_title_words_drops_stop_words_and_main_tag():
    assert title_words("How to sort a List in Python 3?") == {"sort", "list"}
    assert title_words("What does __init__ do?") == {"does", "__init__"}
    assert title_words(None) == frozenset()


def test_bucket_labels():
    assert bucket_labels((1, 2, 5, 10)) == ["1", "2–4", "5–9", "10+"]


def test_concentration_counts_originals_and_pairs():
    # Original 10 has three duplicates, 20 and 30 have one each.
    pairs = _pairs([(1, 10), (2, 10), (3, 10), (4, 20), (5, 30)])
    table = concentration(pairs, edges=(1, 2, 5))
    assert table["originals"].tolist() == [2, 1, 0]
    assert table["pairs"].tolist() == [2, 3, 0]
    assert table["pairs_share"].sum() == pytest.approx(1)


def test_shuffled_pairs_never_returns_a_true_pair():
    pairs = _pairs([(i, i % 7) for i in range(200)])
    mixed = shuffled_pairs(pairs, seed=0)
    true = set(map(tuple, pairs.values.tolist()))
    assert len(mixed) > 0
    assert not true & set(map(tuple, mixed.values.tolist()))


def test_shared_words_and_shares():
    words = pd.Series(
        {1: {"sort", "list"}, 2: {"parse", "json"}, 10: {"sort", "list", "key"}, 20: {"str"}}
    )
    shared = shared_words(_pairs([(1, 10), (2, 20)]), words)
    assert shared.tolist() == [2, 0]
    assert shared_share(shared, top=1) == [0.5, 0.5]


def test_gap_years_is_negative_when_the_original_is_newer():
    created = pd.Series(
        pd.to_datetime(["2020-01-01", "2010-01-01", "2021-01-01"], utc=True), index=[1, 10, 20]
    )
    years = gap_years(_pairs([(1, 10), (1, 20)]), created)
    assert years[0] == pytest.approx(10, abs=0.01)
    assert years[1] == pytest.approx(-1, abs=0.01)
