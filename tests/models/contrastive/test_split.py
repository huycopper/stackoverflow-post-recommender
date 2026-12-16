import pandas as pd
import pytest

from so_recommender.models.contrastive import split as sp


def make_pairs():
    # 1->10, 2->10, 3->11, 4->12, 5->3 (5 closed against 3, itself a duplicate)
    d = pd.to_datetime(
        ["2020-01-01", "2020-02-01", "2020-03-01", "2020-04-01", "2020-05-01"], utc=True
    )
    return pd.DataFrame(
        {"duplicate_id": [1, 2, 3, 4, 5], "original_id": [10, 10, 11, 12, 3], "closed_date": d}
    )


def test_temporal_split_orders_by_closing_date():
    q = sp.temporal_split(make_pairs(), val_frac=0.2, test_frac=0.2)
    assert q.set_index("duplicate_id")["split"].to_dict() == {
        1: "train",
        2: "train",
        3: "train",
        4: "val",
        5: "test",
    }


def test_temporal_split_rejects_bad_fractions():
    with pytest.raises(ValueError):
        sp.temporal_split(make_pairs(), 0.5, 0.5)


def test_closing_date_is_earliest_when_listed_twice():
    pairs = pd.concat(
        [
            make_pairs(),
            pd.DataFrame(
                {
                    "duplicate_id": [1],
                    "original_id": [12],
                    "closed_date": pd.to_datetime(["2019-01-01"], utc=True),
                }
            ),
        ]
    )
    assert str(sp.closing_dates(pairs)[1].date()) == "2019-01-01"


def test_labels_relevant_and_ignore():
    pairs = make_pairs()
    labels = sp.build_labels(pairs, sp.temporal_split(pairs, 0.2, 0.2)).set_index("duplicate_id")
    assert labels.at[1, "relevant"] == [10]
    assert labels.at[1, "ignore"] == [2]  # other duplicate of the same original
    assert labels.at[5, "relevant"] == [3]
    assert labels.at[5, "ignore"] == [11]  # the original's own original


def test_training_pairs_drop_links_to_later_queries():
    pairs = pd.concat(
        [
            make_pairs(),
            pd.DataFrame(
                {
                    "duplicate_id": [2],
                    "original_id": [5],
                    "closed_date": pd.to_datetime(["2020-02-01"], utc=True),
                }
            ),
        ],
        ignore_index=True,
    )
    labels = sp.build_labels(pairs, sp.temporal_split(pairs, 0.2, 0.2))
    train = sp.training_pairs(pairs, labels, "train")
    assert set(map(tuple, train.to_numpy())) == {(1, 10), (2, 10), (3, 11)}  # (2, 5): 5 is test
    val = sp.training_pairs(pairs, labels, "val")
    assert set(map(tuple, val.to_numpy())) == {(4, 12)}
