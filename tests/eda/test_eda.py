import pandas as pd
import pytest

pytest.importorskip("sklearn")

from so_recommender.eda.summary import describe, word_count  # noqa: E402


def test_describe_reports_location_scale_and_shape():
    d = describe(pd.Series([17, 19, 21, 22, 23, 23, 23, 38]))  # the L4 slide example
    assert d["median"] == 22.5 and d["mode"] == 23 and d["count"] == 8
    assert d["skewness"] > 0  # long right tail (38)
    assert describe(pd.Series([], dtype=float)) == {"count": 0}


def test_word_count():
    assert word_count("Use dict.update() & co") == 4
    assert word_count(None) == 0


def test_group_profile_uses_rank_and_keeps_raw_median():
    from so_recommender.eda.figures import group_profile

    q = pd.DataFrame(
        {
            "role": ["duplicate"] * 3 + ["other"] * 3,
            "views": [1, 2, 3, 10, 20, 30],
        }
    )
    profile = group_profile(q, ["views"], ["duplicate", "other"])
    assert profile["views"]["duplicate"]["median"] == 2
    assert profile["views"]["other"]["median"] == 20
    # Ranks are percentiles among all rows: the "other" median is above the "duplicate" one.
    assert profile["views"]["other"]["rank_median"] > profile["views"]["duplicate"]["rank_median"]
    assert (
        0
        < profile["views"]["duplicate"]["rank_q1"]
        <= profile["views"]["duplicate"]["rank_q3"]
        <= 1
    )


def test_group_profile_ties_share_rank():
    from so_recommender.eda.figures import group_profile

    q = pd.DataFrame({"role": ["duplicate", "duplicate", "other", "other"], "score": [0, 0, 0, 5]})
    profile = group_profile(q, ["score"], ["duplicate", "other"])
    assert profile["score"]["duplicate"]["median"] == 0
    # Three zeros share one average rank: (1 + 2 + 3) / 3 = 2 of 4 rows.
    assert profile["score"]["duplicate"]["rank_median"] == 0.5
