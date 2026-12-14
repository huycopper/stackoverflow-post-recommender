"""Figures for the report. Labels are in English so they can go on the slides as they are.

Every number printed on a figure (shares, sample sizes, correlations) is computed from the data
of the run, so the notes stay true when the data grows.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pandas.plotting import scatter_matrix as pd_scatter_matrix

from .style import DIVERGING, INK_2, MUTED, OTHER, SERIES, footnote, save

ROLE_LABELS = {"duplicate": "closed as duplicate", "other": "other questions"}
SHORT_ROLE = {"duplicate": "dup.", "other": "other"}


def _partial_last_month(ts: pd.Series) -> bool:
    last = ts.max()
    return bool(last.day < last.days_in_month)


def monthly_counts(q: pd.DataFrame, path: Path) -> str:
    """Run sequence plot of questions per month, and the share closed as duplicates per year."""
    ts = q["creation_date"].dt.tz_localize(None)
    month = ts.dt.to_period("M")
    all_q = q.groupby(month).size()
    dup = q[q["role"] == "duplicate"].groupby(month).size().reindex(all_q.index, fill_value=0)
    partial = _partial_last_month(ts)

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(13, 4), gridspec_kw={"width_ratios": [2.3, 1]})
    x = all_q.index.to_timestamp()
    full = slice(None, -1) if partial else slice(None)
    ax.plot(x[full], all_q.values[full], color=SERIES[0], label="all questions")
    ax.plot(x[full], dup.values[full], color=SERIES[1], label=ROLE_LABELS["duplicate"])
    if partial:
        # Explained in the footnote, so no label can cross the lines whatever the data.
        ax.scatter(x[-1:], all_q.values[-1:], s=30, facecolors="none", edgecolors=SERIES[0])
    peak = all_q.idxmax()
    ax.annotate(
        f"peak: {all_q.max():,} questions ({peak})",
        (peak.to_timestamp(), all_q.max()),
        xytext=(-130, -8),
        textcoords="offset points",
        fontsize=8,
        color=INK_2,
    )
    ax.set_title("Run sequence plot: questions per month")
    ax.set_ylabel("questions per month")
    ax.legend(loc="upper left")

    year = ts.dt.year
    share = q.groupby(year)["role"].apply(lambda s: float((s == "duplicate").mean()) * 100)
    last_year_partial = ts.max() < pd.Timestamp(year=int(ts.max().year), month=12, day=31)
    labels = [str(y) for y in share.index]
    bars = ax2.bar(labels, share.values, color=SERIES[1], width=0.7)
    if last_year_partial:
        bars[-1].set_hatch("//")
        bars[-1].set_edgecolor("#fcfcfb")
        labels[-1] += "*"
    ax2.set_xticks(range(len(labels)), labels, rotation=90, fontsize=8)
    ax2.set_title("Share closed as duplicate, per year")
    ax2.set_ylabel("% of the year's questions")
    note = (
        "Sampled through top-voted seeds and the questions linking to them: counts per year and "
        "the duplicate share partly reflect how the data was collected, not only Stack Overflow."
    )
    if partial:
        note += f"\n○ Last month, incomplete (to {ts.max():%d %b %Y}), not joined to the line."
    if last_year_partial:
        note += f" (*) Last year only to {ts.max():%d %b}."
    footnote(fig, note)
    return save(fig, path)


def top_tags(q: pd.DataFrame, path: Path, n: int = 20, main_tag: str = "python") -> str:
    """Most common tags, without the tag the data was collected by (it would dwarf the rest)."""
    total = len(q)
    counts = q["tags"].explode().value_counts()
    main_share = float(counts.get(main_tag, 0)) / total
    without_main = float((~q["tags"].map(lambda t: main_tag in list(t))).mean())
    singles = float((counts == 1).mean())
    top = counts.drop(main_tag, errors="ignore").head(n)[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 6.2))
    ax.barh(top.index, top.values, color=SERIES[0], height=0.7)
    ax.grid(axis="y", visible=False)
    for y, v in enumerate(top.values):
        ax.text(v, y, f" {v:,} ({v / total:.1%})", va="center", fontsize=8, color=INK_2)
    ax.set_xlim(0, top.values.max() * 1.22)
    ax.set_title(f"Bar chart: {n} most common tags (without {main_tag})")
    ax.set_xlabel("questions")
    footnote(
        fig,
        f"{main_tag} is on {main_share:.1%} of questions. {without_main:.1%} do not carry it, "
        "many of them Python questions tagged with a version or a library (python-3.x, "
        f"django, pandas...).\n{len(counts):,} distinct tags, {singles:.0%} of them used by a "
        "single question.",
    )
    return save(fig, path)


def _log_hist(ax, values: pd.Series, title: str, xlabel: str) -> None:
    v = values[values > 0]
    bins = np.logspace(0, np.log10(max(v.max(), 10)), 40)
    ax.hist(v, bins=bins, color=SERIES[0], edgecolor="#fcfcfb", linewidth=0.5)
    ax.set_xscale("log")
    ax.axvline(values.median(), color=INK_2, linewidth=1, linestyle="--")
    ax.text(
        values.median(),
        ax.get_ylim()[1] * 0.92,
        f" median {values.median():g}",
        color=INK_2,
        fontsize=8,
    )
    ax.set_title(title, fontsize=10)
    ax.set_xlabel(xlabel)


def histograms(q: pd.DataFrame, path: Path) -> str:
    """Lengths of the question and the number of comments under it, one variable at a time."""
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    _log_hist(axes[0], q["body_words"], "Question body length (code excluded)", "words (log)")
    _log_hist(axes[1], q["title_chars"], "Title length", "characters (log)")
    counts = q["comment_count"].clip(upper=15).value_counts().sort_index()
    axes[2].bar(counts.index, counts.values, color=SERIES[0], width=0.8)
    axes[2].set_title("Comments per question (15 = 15 or more)", fontsize=10)
    axes[2].set_xlabel("comments")
    axes[2].set_xticks(range(0, 16, 3))
    for ax in axes:
        ax.set_ylabel("questions")
    fig.suptitle("Histograms: one variable at a time", fontweight="bold")
    fig.tight_layout()
    footnote(
        fig,
        "Lengths on a log scale because they are right-skewed. Comments per question counts "
        f"comments on the question only; {int((q['comment_count'] == 0).sum()):,} questions "
        "have none.",
    )
    return save(fig, path)


def box_by_role(q: pd.DataFrame, roles: list[str], path: Path) -> str:
    """Does the role (duplicate / other) change the distribution?"""
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, col, label in zip(
        axes,
        ["comment_count", "body_words", "score"],
        ["comments", "words in body", "score (symlog)"],
        strict=True,
    ):
        data = [q.loc[q["role"] == r, col] for r in roles]
        ax.boxplot(
            data,
            tick_labels=[ROLE_LABELS[r] for r in roles],
            showfliers=False,
            showmeans=True,
            patch_artist=True,
            boxprops={"facecolor": "#cde2fb", "edgecolor": SERIES[0]},
            medianprops={"color": SERIES[0], "linewidth": 2},
            meanprops={
                "marker": "D",
                "markerfacecolor": SERIES[1],
                "markeredgecolor": SERIES[1],
                "markersize": 5,
            },
            whiskerprops={"color": MUTED},
            capprops={"color": MUTED},
        )
        if col == "score":
            ax.set_yscale("symlog")
        ax.set_title(label, fontsize=10)
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("Box plot by question type (◆ = mean, outliers not drawn)", fontweight="bold")
    fig.tight_layout()
    footnote(
        fig,
        f'Outliers not drawn; the top score is {int(q["score"].max()):,}. "Other questions" '
        "include the popular originals (the clean data has no duplicate pairs), which pulls the "
        "scores of that group up.",
    )
    return save(fig, path)


def scatter_score_views(
    qs: pd.DataFrame,
    roles: list[str],
    path: Path,
    *,
    n_total: int,
    rho: float,
    n_one_view: int,
) -> str:
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    colors = dict(zip(roles, [SERIES[1], OTHER], strict=True))
    # Grey "other" first so the coloured role is drawn on top of it.
    for role in sorted(roles, key=lambda r: r != "other"):
        color = colors[role]
        part = qs[qs["role"] == role]
        ax.scatter(
            part["view_count"].clip(lower=1),
            part["score"],
            s=9,
            alpha=0.5,
            color=color,
            edgecolors="none",
            label=ROLE_LABELS[role],
        )
    ax.set_xscale("log")
    ax.set_yscale("symlog")
    ax.set_xlabel("views (log)")
    ax.set_ylabel("score (symlog)")
    ax.set_title(f"Scatter plot: score vs. views ({len(qs):,} random of {n_total:,})")
    ax.legend(markerscale=2)
    footnote(
        fig,
        f"{len(qs):,} random questions drawn; the coefficient uses all {n_total:,}: Spearman "
        f"ρ = {rho:.2f}.\n{n_one_view:,} questions have exactly 1 view (left edge, cause "
        "unknown). Correlation is not causation: older questions collect both votes and views.",
    )
    return save(fig, path)


def scatter_matrix(qs: pd.DataFrame, columns: list[str], path: Path) -> str:
    data = np.sign(qs[columns]) * np.log1p(qs[columns].abs())
    axes = pd_scatter_matrix(
        data,
        figsize=(9, 9),
        alpha=0.25,
        s=4,
        color=SERIES[0],
        diagonal="hist",
        hist_kwds={"color": SERIES[0], "bins": 30},
    )
    for ax in axes.flat:
        ax.grid(False)
        ax.xaxis.label.set_size(8)
        ax.yaxis.label.set_size(8)
    fig = axes[0, 0].get_figure()
    fig.suptitle(f"Scatterplot matrix (log1p, {len(qs):,} questions)", fontweight="bold")
    return save(fig, path)


def correlation_heatmap(corr: pd.DataFrame, path: Path) -> str:
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(corr.values, cmap=DIVERGING, vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(corr)), corr.index)
    ax.grid(False)
    for i in range(len(corr)):
        for j in range(len(corr)):
            v = corr.values[i, j]
            ax.text(
                j,
                i,
                f"{v:.2f}",
                ha="center",
                va="center",
                fontsize=7,
                color="#ffffff" if abs(v) > 0.6 else INK_2,
            )
    fig.colorbar(im, ax=ax, shrink=0.8)
    ax.set_title("Spearman correlation between numeric variables")
    footnote(
        fig,
        "Spearman rank correlation (-1 to 1) over all questions. comment_count counts comments "
        "on the question only.\nBelow 0.2 is very weak even when significant; the figure does not "
        "say whether the content of comments improves recommendations.",
    )
    return save(fig, path)


def svd_scatter(
    qs: pd.DataFrame, two_d: np.ndarray, path: Path, *, explained: float, n_terms: int
) -> str:
    """SVD projection coloured by the main library tag (3 slots + grey for the rest)."""
    main = ["pandas", "django", "numpy"]
    label = qs["tags"].map(lambda tags: next((t for t in main if t in tags), "other")).to_numpy()
    fig, ax = plt.subplots(figsize=(7.5, 6))
    ax.scatter(
        *two_d[label == "other"].T, s=5, alpha=0.35, color=OTHER, edgecolors="none", label="other"
    )
    for tag, color in zip(main, SERIES[:3], strict=True):
        ax.scatter(
            *two_d[label == tag].T, s=6, alpha=0.6, color=color, edgecolors="none", label=tag
        )
    ax.set_xlabel("SVD component 1")
    ax.set_ylabel("SVD component 2")
    ax.set_title(f"SVD: TF-IDF projected to 2 dimensions ({len(qs):,} questions)")
    ax.legend(markerscale=3)
    footnote(
        fig,
        f"Two dimensions keep only {explained:.1%} of the variance; TF-IDF matrix of "
        f"{len(qs):,} questions × {n_terms:,} terms. Dots close on the figure may be far apart in "
        "the full space.\nColour by priority pandas, django, numpy (a question with several of "
        "them takes the first).",
    )
    return save(fig, path)


def elbow(inertia: dict[int, float], path: Path) -> str:
    fig, ax = plt.subplots(figsize=(6, 3.9))
    ks = list(inertia)
    vals = list(inertia.values())
    ax.plot(ks, vals, color=SERIES[0], marker="o", markersize=5)
    ax.set_xlabel("number of clusters k")
    ax.set_ylabel("inertia")
    ax.set_title("K-means: elbow method")
    steps = [(a - b) / a for a, b in zip(vals, vals[1:], strict=False)]
    total = (vals[0] - vals[-1]) / vals[0]
    footnote(
        fig,
        f"Each extra cluster lowers inertia by {min(steps):.1%} to {max(steps):.1%}; "
        f"{total:.1%} in total from k = {ks[0]} to {ks[-1]}.",
    )
    return save(fig, path)


def group_profile(
    q: pd.DataFrame, columns: list[str], roles: list[str]
) -> dict[str, dict[str, dict[str, float]]]:
    """Per column and role: Q1, median and Q3 of the raw value, and of its percentile rank among
    all questions (0 = lowest, 1 = highest). The rank puts variables of different units on one
    0-1 scale without a log transform, and ties (many zeros) share their average rank."""
    ranks = q[columns].rank(pct=True)
    out: dict[str, dict[str, dict[str, float]]] = {}
    for col in columns:
        out[col] = {}
        for role in roles:
            mask = q["role"] == role
            raw, rank = q.loc[mask, col], ranks.loc[mask, col]
            out[col][role] = {
                "q1": float(raw.quantile(0.25)),
                "median": float(raw.median()),
                "q3": float(raw.quantile(0.75)),
                "rank_q1": float(rank.quantile(0.25)),
                "rank_median": float(rank.median()),
                "rank_q3": float(rank.quantile(0.75)),
            }
    return out


def _compact(value: float) -> str:
    if abs(value) >= 1000:
        return f"{value:,.0f}"
    return f"{value:g}" if float(value).is_integer() else f"{value:.1f}"


def parallel_coordinates(
    profile: dict[str, dict[str, dict[str, float]]],
    labels: dict[str, str],
    roles: list[str],
    path: Path,
    *,
    n_by_role: dict[str, int],
) -> str:
    """Do duplicate questions look different from the others on several variables at once?

    One line per role (the group median), a band from Q1 to Q3. 93k lines would be one blot, so
    the groups are summarised; each axis is the percentile rank among all questions.
    """
    columns = list(profile)
    x = np.arange(len(columns))
    colors = dict(zip(roles, [SERIES[1], SERIES[0]], strict=True))
    fig, ax = plt.subplots(figsize=(11, 5.5))
    for role in roles:
        color = colors[role]
        median = [profile[c][role]["rank_median"] for c in columns]
        ax.fill_between(
            x,
            [profile[c][role]["rank_q1"] for c in columns],
            [profile[c][role]["rank_q3"] for c in columns],
            color=color,
            alpha=0.15,
            linewidth=0,
        )
        ax.plot(
            x,
            median,
            "-o",
            color=color,
            label=f"{ROLE_LABELS[role]} ({n_by_role[role]:,})",
        )
    for pos in x:
        ax.axvline(pos, color=MUTED, linewidth=0.8, zorder=0)
    ax.set_xticks(x)
    ax.set_xticklabels(
        [
            labels[c]
            + "\n"
            + "\n".join(f"{SHORT_ROLE[r]} {_compact(profile[c][r]['median'])}" for r in roles)
            for c in columns
        ],
        fontsize=9,
    )
    ax.set_ylim(-0.02, 1.02)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_ylabel("percentile rank among all questions")
    ax.grid(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.set_title("Parallel coordinates: duplicates vs. other questions")
    ax.legend(loc="upper center", ncol=2)
    footnote(
        fig,
        "Lines are group medians, bands span Q1 to Q3. Each axis is the percentile rank among "
        "all questions (0% = lowest); numbers under the names are the raw medians.\nVariables "
        "with many ties (score, comments) can share a median while their tails differ: see "
        "figure 4. Only neighbouring axes can be compared.",
    )
    return save(fig, path)
