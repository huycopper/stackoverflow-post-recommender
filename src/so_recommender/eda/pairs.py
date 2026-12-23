"""EDA of the duplicate pairs: closed question -> the original it was closed against (D21).

Three questions, each tied to a choice in the model:
- How are the duplicates spread over the originals? (a few popular originals dominate training)
- Do the two titles share words? (whether keyword search can find the original)
- How long after the original is the duplicate asked? (a split by date is realistic)

Input: data/clean/duplicate_pairs.parquet, written by scripts/duplicate_pairs.py.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from .style import INK_2, OTHER, SERIES, footnote, save

PAIRS_FILE = "duplicate_pairs.parquet"
# Lower edges of the "duplicates per original" groups; the last one is open.
BUCKETS = (1, 2, 5, 10, 50, 100)
# Shared title words shown one by one; the last group is "this many or more".
MAX_SHARED = 4
MAIN_TAG = "python"
DAYS_PER_YEAR = 365.25
_TOKEN = re.compile(r"[a-z_][a-z0-9_]+")


def load_pairs(clean_dir: Path) -> pd.DataFrame:
    """Pairs with both questions in the clean data, one row per link."""
    pairs = pd.read_parquet(clean_dir / PAIRS_FILE)
    pairs = pairs.loc[pairs["both_in_clean"], ["duplicate_id", "original_id", "closed_date"]]
    return pairs.drop_duplicates(["duplicate_id", "original_id"]).reset_index(drop=True)


def title_words(title: str | None, main_tag: str = MAIN_TAG) -> frozenset[str]:
    """Distinct words of a title, without English stop words and the tag every post is about."""
    words = _TOKEN.findall((title or "").lower())
    return frozenset(w for w in words if w not in ENGLISH_STOP_WORDS and w != main_tag)


def bucket_labels(edges: tuple[int, ...] = BUCKETS) -> list[str]:
    labels = []
    for low, following in zip(edges[:-1], edges[1:], strict=True):
        labels.append(str(low) if following - low == 1 else f"{low}–{following - 1}")
    return [*labels, f"{edges[-1]}+"]


def concentration(pairs: pd.DataFrame, edges: tuple[int, ...] = BUCKETS) -> pd.DataFrame:
    """Originals grouped by their number of duplicates: how many originals, how many pairs."""
    counts = pairs.groupby("original_id").size()
    group = pd.cut(counts, [*edges, np.inf], right=False, labels=bucket_labels(edges))
    table = counts.groupby(group, observed=False).agg(originals="size", pairs="sum")
    table["originals_share"] = table["originals"] / table["originals"].sum()
    table["pairs_share"] = table["pairs"] / table["pairs"].sum()
    return table


def shuffled_pairs(pairs: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Unrelated pairs with the same questions on both sides: the originals are permuted.

    Rows that land on a true pair again are dropped.
    """
    rng = np.random.default_rng(seed)
    mixed = pd.DataFrame(
        {
            "duplicate_id": pairs["duplicate_id"].to_numpy(),
            "original_id": rng.permutation(pairs["original_id"].to_numpy()),
        }
    )
    true = pd.MultiIndex.from_frame(pairs[["duplicate_id", "original_id"]])
    keep = ~pd.MultiIndex.from_frame(mixed).isin(true)
    return mixed[keep].reset_index(drop=True)


def shared_words(pairs: pd.DataFrame, words: pd.Series) -> pd.Series:
    """Number of title words the two questions of each pair have in common."""
    return pd.Series(
        [
            len(words[d] & words[o])
            for d, o in zip(pairs["duplicate_id"], pairs["original_id"], strict=True)
        ],
        index=pairs.index,
        dtype="int64",
    )


def shared_share(shared: pd.Series, top: int = MAX_SHARED) -> list[float]:
    """Share of pairs with 0, 1, ... and `top` or more words in common."""
    counts = shared.clip(upper=top).value_counts().reindex(range(top + 1), fill_value=0)
    return (counts / len(shared)).tolist()


def gap_years(pairs: pd.DataFrame, created: pd.Series) -> pd.Series:
    """Years from the original to the duplicate; negative when the original is the newer one."""
    delta = pairs["duplicate_id"].map(created) - pairs["original_id"].map(created)
    return delta.dt.total_seconds() / 86_400 / DAYS_PER_YEAR


def concentration_chart(table: pd.DataFrame, n_top: int, top_share: float, path: Path) -> str:
    """Share of originals and share of pairs, per number of duplicates of the original."""
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    x = np.arange(len(table))
    width = 0.38
    for offset, column, color, label in (
        (-width / 2, "originals_share", OTHER, "share of originals"),
        (width / 2, "pairs_share", SERIES[0], "share of duplicate pairs"),
    ):
        values = table[column].to_numpy() * 100
        ax.bar(x + offset, values, width=width - 0.03, color=color, label=label)
        for xi, v in zip(x + offset, values, strict=True):
            ax.text(xi, v + 0.8, f"{v:.1f}", ha="center", fontsize=8, color=INK_2)
    ax.set_xticks(x, table.index)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("duplicates of the original")
    ax.set_ylabel("%")
    ax.set_title("A few originals collect most of the duplicates")
    ax.legend(loc="upper right")
    footnote(
        fig,
        f"{int(table['originals'].sum()):,} originals, {int(table['pairs'].sum()):,} pairs. "
        f"The {n_top} most duplicated originals hold {top_share:.1%} of the pairs.\n"
        "Counts within the collected data, which starts from top-voted questions.",
    )
    return save(fig, path)


def shared_words_chart(
    duplicate: list[float], unrelated: list[float], n: int, main_tag: str, path: Path
) -> str:
    """Title words in common: duplicate pairs against unrelated pairs of the same questions."""
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    x = np.arange(len(duplicate))
    width = 0.38
    for offset, shares, color, label in (
        (-width / 2, duplicate, SERIES[0], "duplicate pairs"),
        (width / 2, unrelated, OTHER, "unrelated pairs (originals shuffled)"),
    ):
        values = np.asarray(shares) * 100
        ax.bar(x + offset, values, width=width - 0.03, color=color, label=label)
        for xi, v in zip(x + offset, values, strict=True):
            text = f"{v:.1f}" if v == 0 or v >= 0.05 else "<0.1"
            ax.text(xi, v + 1.2, text, ha="center", fontsize=8, color=INK_2)
    ax.set_xticks(x, [*map(str, range(len(duplicate) - 1)), f"{len(duplicate) - 1}+"])
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("title words in common")
    ax.set_ylabel("% of pairs")
    ax.set_title("Many duplicates share no title word with their original")
    ax.legend(loc="upper right")
    footnote(fig, f'{n:,} duplicate pairs. English stop words and "{main_tag}" are not counted.')
    return save(fig, path)


def gap_chart(years: pd.Series, path: Path) -> str:
    """How long after the original the duplicate was asked."""
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    low, high = int(np.floor(years.min())), int(np.ceil(years.max()))
    bins = np.arange(low, high + 1)
    ax.hist(years[years >= 0], bins=bins, color=SERIES[0], edgecolor="#fcfcfb", linewidth=1)
    ax.hist(years[years < 0], bins=bins, color=OTHER, edgecolor="#fcfcfb", linewidth=1)
    median = float(years.median())
    ax.axvline(median, color=INK_2, linewidth=1, linestyle="--")
    ax.text(median, ax.get_ylim()[1] * 0.96, f" median {median:.1f} years", fontsize=8, color=INK_2)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("years from the original to the duplicate")
    ax.set_ylabel("pairs")
    ax.set_title("Duplicates keep arriving years after the original")
    footnote(
        fig,
        f"{len(years):,} pairs, one bar per year. Grey: the original is newer than the "
        f"duplicate ({(years < 0).mean():.1%}).",
    )
    return save(fig, path)


def run_pairs(
    q: pd.DataFrame, pairs: pd.DataFrame, figures: Path, seed: int, n_top: int = 100
) -> tuple[dict[str, Any], list[str]]:
    """Figures 15-17 and their numbers. `q` needs question_id, title, tags and creation_date."""
    posts = q.set_index("question_id")
    counts = pairs.groupby("original_id").size().sort_values(ascending=False)
    top_share = float(counts.head(n_top).sum() / counts.sum())
    table = concentration(pairs)

    words = posts["title"].map(title_words)
    shared = shared_words(pairs, words)
    unrelated = shared_words(shuffled_pairs(pairs, seed), words)
    dup_shares, unrelated_shares = shared_share(shared), shared_share(unrelated)

    years = gap_years(pairs, posts["creation_date"])
    tags = posts["tags"].map(lambda t: frozenset(t) - {MAIN_TAG})
    common_tag = [
        bool(tags[d] & tags[o])
        for d, o in zip(pairs["duplicate_id"], pairs["original_id"], strict=True)
    ]
    figs = [
        concentration_chart(table, n_top, top_share, figures / "fig15_duplicates_per_original.png"),
        shared_words_chart(
            dup_shares, unrelated_shares, len(pairs), MAIN_TAG, figures / "fig16_title_overlap.png"
        ),
        gap_chart(years, figures / "fig17_duplicate_gap.png"),
    ]
    info = {
        "pairs": int(len(pairs)),
        "duplicates": int(pairs["duplicate_id"].nunique()),
        "originals": int(len(counts)),
        "originals_per_duplicate_mean": round(len(pairs) / pairs["duplicate_id"].nunique(), 3),
        "by_duplicates_of_original": {
            label: {
                "originals": int(row["originals"]),
                "originals_share": round(float(row["originals_share"]), 4),
                "pairs": int(row["pairs"]),
                "pairs_share": round(float(row["pairs_share"]), 4),
            }
            for label, row in table.iterrows()
        },
        "top_originals_n": n_top,
        "top_originals_pairs_share": round(top_share, 4),
        "most_duplicated": [
            {"question_id": int(i), "title": posts.at[i, "title"], "duplicates": int(n)}
            for i, n in counts.head(10).items()
        ],
        "title_words_in_common": {
            "groups": [*map(str, range(MAX_SHARED)), f"{MAX_SHARED}+"],
            "duplicate_pairs": [round(v, 4) for v in dup_shares],
            "unrelated_pairs": [round(v, 4) for v in unrelated_shares],
        },
        "gap_years": {
            "median": round(float(years.median()), 2),
            "q1": round(float(years.quantile(0.25)), 2),
            "q3": round(float(years.quantile(0.75)), 2),
            "over_5_years": round(float((years > 5).mean()), 4),
            "original_newer": round(float((years < 0).mean()), 4),
        },
        "share_a_tag_besides_main": round(float(np.mean(common_tag)), 4),
    }
    return info, figs
