# ruff: noqa: E501
"""Replace the EDA slide of the English progress deck with two simple EDA figures and captions.

    uv run --group eda --with python-pptx python scripts/slides/build_eda_slide.py \
        DECK.pptx OUT.pptx [--drop 10] [--slide 13] [--clean data/clean]

The figures are plain bar charts (comments per question, score), drawn here in English at slide
size from `data/clean/questions.parquet`, so the numbers in the slide are never typed by hand:
rerun the cleaning, then this script. The Vietnamese report figures are not touched.
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

from so_recommender.eda import style  # noqa: E402
from so_recommender.eda.style import INK, INK_2, SERIES  # noqa: E402
from so_recommender.eda.summary import word_count  # noqa: E402

RED = "#c00000"  # the deck's accent colour, used to highlight one bar
FIG_W, FIG_H = 4.4, 3.3  # inches on the slide: text in the PNG is its real size in points


def _stats(values: pd.Series) -> str:
    """Mean, median and mode of a numeric column, for the caption under a figure."""
    return f"mean {values.mean():.1f}, median {values.median():g}, mode {values.mode().iloc[0]:g}"


def _num(value: float) -> str:
    return f"{value:,.0f}" if abs(value) >= 1000 else f"{value:g}"


def _bars(
    labels: list[str], shares: list[float], highlight: set[int], title: str, xlabel: str, path: Path
) -> None:
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    colors = [RED if i in highlight else "#9aa7b8" for i in range(len(labels))]
    bars = ax.bar(labels, [100 * v for v in shares], color=colors, width=0.7)
    for bar, share in zip(bars, shares, strict=True):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.8,
            f"{share:.1%}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=INK,
        )
    ax.set_ylim(0, 100 * max(shares) * 1.18)
    ax.set_ylabel("share of questions (%)", fontsize=8.5, color=INK_2)
    ax.set_xlabel(xlabel, fontsize=8.5, color=INK_2)
    ax.tick_params(labelsize=8.5)
    ax.grid(axis="x", visible=False)
    ax.set_title(title, fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)


def comment_figure(q: pd.DataFrame, path: Path) -> float:
    counts = q["comment_count"].clip(upper=5)
    share = counts.value_counts(normalize=True).sort_index()
    labels = [str(i) if i < 5 else "5+" for i in share.index]
    _bars(
        labels,
        share.tolist(),
        {0},
        "Comments per question",
        "number of comments on the question",
        path,
    )
    return float(share.loc[0])


def score_figure(q: pd.DataFrame, path: Path) -> None:
    edges = [
        (-99, -1, "below 0"),
        (0, 0, "0"),
        (1, 1, "1"),
        (2, 5, "2-5"),
        (6, 20, "6-20"),
        (21, 10**9, "21+"),
    ]
    shares = [float(q["score"].between(lo, hi).mean()) for lo, hi, _ in edges]
    labels = [label for _, _, label in edges]
    _bars(labels, shares, set(), "Question score", "score (votes)", path)


def _set_text(shape, text: str, size: float | None = None, bold: bool | None = None) -> None:
    """Replace a shape's text, keeping the formatting of its first run."""
    paragraph = shape.text_frame.paragraphs[0]
    runs = paragraph.runs
    runs[0].text = text
    for extra in runs[1:]:
        extra._r.getparent().remove(extra._r)
    for extra in shape.text_frame.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    if size is not None:
        runs[0].font.size = Pt(size)
    if bold is not None:
        runs[0].font.bold = bold


def drop_slide(prs, number: int) -> None:
    ids = prs.slides._sldIdLst
    slide_id = list(ids)[number - 1]
    prs.part.drop_rel(slide_id.rId)
    ids.remove(slide_id)


def tags_figure(q: pd.DataFrame, path: Path, main_tag: str = "python", top: int = 10) -> dict:
    n = len(q)
    counts = q["tags"].explode().value_counts()
    others = counts.drop(main_tag, errors="ignore").head(top)
    shares = (others / n).iloc[::-1]
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    bars = ax.barh(shares.index, 100 * shares.to_numpy(), color="#9aa7b8", height=0.7)
    for bar, share in zip(bars, shares, strict=True):
        ax.text(
            bar.get_width() + 0.2,
            bar.get_y() + bar.get_height() / 2,
            f"{share:.1%}",
            va="center",
            fontsize=8.5,
            color=INK,
        )
    ax.set_xlim(0, 100 * shares.max() * 1.2)
    ax.set_xlabel("share of questions (%)", fontsize=8.5, color=INK_2)
    ax.tick_params(labelsize=8.5)
    ax.grid(axis="y", visible=False)
    ax.set_title(f"Bar chart: top tags (without {main_tag})", fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return {
        "main_share": float(counts.get(main_tag, 0) / n),
        "top": [(t, float(c / n)) for t, c in others.head(3).items()],
        "stats": _stats(q["tags"].map(len)),
    }


def months_figure(q: pd.DataFrame, path: Path) -> dict:
    dates = pd.to_datetime(q["creation_date"]).dt.tz_localize(None)
    monthly = dates.dt.to_period("M").value_counts().sort_index()
    full = monthly.iloc[:-1]  # the last month is not finished when the crawl stops
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    ax.plot(full.index.to_timestamp(), full.to_numpy(), color=RED, linewidth=2)
    ax.set_ylabel("questions per month", fontsize=8.5, color=INK_2)
    ax.set_ylim(0, full.max() * 1.1)
    ax.tick_params(labelsize=8.5)
    ax.set_title("Run sequence plot: questions per month", fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    yearly = dates.dt.year.value_counts().sort_index()
    complete = yearly.iloc[:-1]  # the last year is partial
    peak = int(complete.idxmax())
    return {
        "peak_year": peak,
        "peak_questions": int(complete.max()),
        "first": str(full.index.min()),
        "last": str(full.index.max()),
    }


def _templates(slide) -> dict:
    """Detached copies of the shapes that every new slide is built from."""
    shapes = {s.name: s for s in slide.shapes}
    names = {
        "title": "Title 1",
        "number": "Slide Number Placeholder 1",
        "lead": "Rectangle 3",
        "head": "Rectangle 4",
        "body": "Rectangle 5",
        "note": "Rectangle 10",
    }
    return {k: copy.deepcopy(shapes[v]._element) for k, v in names.items()}


def _add(slide, element, left, top, width, height):
    slide.shapes._spTree.append(copy.deepcopy(element))
    shape = slide.shapes[-1]
    shape.left, shape.top, shape.width, shape.height = (
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.text_frame.word_wrap = True
    return shape


def fill_slide(slide, templates: dict, title: str, lead: str, items: list, note: str) -> None:
    """A slide with a lead-in line, two figures with a headline and text under each, and a note.

    `items` is a list of (picture path, headline, text)."""
    for shape in list(slide.shapes):
        shape._element.getparent().remove(shape._element)
    slide.shapes._spTree.append(copy.deepcopy(templates["title"]))
    slide.shapes._spTree.append(copy.deepcopy(templates["number"]))
    _set_text(slide.shapes[0], title)
    left, right = 0.5, 5.1
    figure_top, caption_top = 1.55, 4.95
    _set_text(_add(slide, templates["lead"], left, 1.0, 9.0, 0.45), lead, size=15)
    for x, (picture, headline, text) in zip((left, right), items, strict=True):
        slide.shapes.add_picture(
            str(picture), Inches(x), Inches(figure_top), Inches(FIG_W), Inches(FIG_H)
        )
        _set_text(
            _add(slide, templates["head"], x, caption_top, FIG_W, 0.35),
            headline,
            size=15,
            bold=True,
        )
        _set_text(
            _add(slide, templates["body"], x, caption_top + 0.38, FIG_W, 1.0), text, size=11.5
        )
    _set_text(_add(slide, templates["note"], left, 6.45, 9.0, 0.4), note, size=9.5)


def rebuild_slide(slide, q: pd.DataFrame, fig_dir: Path, templates: dict) -> None:
    no_comment = comment_figure(q, fig_dir / "eda_comments_en.png")
    score_figure(q, fig_dir / "eda_score_en.png")
    low_score = float((q["score"] <= 1).mean())
    items = [
        (
            fig_dir / "eda_comments_en.png",
            f"{no_comment:.1%} of questions have no comment",
            "For these questions, content only (C) and content plus comments (C+Cm) are the "
            "same text, so we also report results on questions that have comments. "
            f"Comments per question: {_stats(q['comment_count'])}.",
        ),
        (
            fig_dir / "eda_score_en.png",
            f"{low_score:.0%} of questions score 1 or less",
            f"Score: {_stats(q['score'])}. The mean is far above the median because a few very "
            "popular questions pull it up, so we describe skewed numbers with the median.",
        ),
    ]
    fill_slide(
        slide,
        templates,
        "Exploratory data analysis",
        f"A first look at the {len(q):,} clean questions.",
        items,
        "Shares are computed on all clean questions. Comment count covers comments on the "
        "question only, not on its answers.",
    )


def followup_slide(prs, after: int, q: pd.DataFrame, fig_dir: Path, templates: dict) -> None:
    tags = tags_figure(q, fig_dir / "eda_tags_en.png")
    months = months_figure(q, fig_dir / "eda_months_en.png")
    top = ", ".join(f"{t} ({share:.0%})" for t, share in tags["top"])
    items = [
        (
            fig_dir / "eda_tags_en.png",
            f"{tags['main_share']:.0%} of questions are tagged python",
            f"The next most common tags are {top}. Tags per question: {tags['stats']}.",
        ),
        (
            fig_dir / "eda_months_en.png",
            f"Most posted in {months['peak_year']}",
            f"{months['peak_questions']:,} questions are from {months['peak_year']}, the busiest "
            "full year. The data follows how the crawl found questions, so it is not a random "
            "sample of Stack Overflow.",
        ),
    ]
    layout = prs.slides[after - 1].slide_layout
    slide = prs.slides.add_slide(layout)
    fill_slide(
        slide,
        templates,
        "Exploratory data analysis (2)",
        "Which topics and which years the clean questions cover.",
        items,
        "Tags are shown as a share of all clean questions. The last, unfinished month is left out "
        "of the line chart.",
    )
    ids = prs.slides._sldIdLst
    element = list(ids)[-1]
    ids.remove(element)
    ids.insert(after, element)


STAT_ROWS = [
    ("Score", "score"),
    ("Views", "view_count"),
    ("Answers", "answer_count"),
    ("Comments", "comment_count"),
    ("Tags", "n_tags"),
]
STAT_COLUMNS = ["Mean", "Median", "Mode", "Std", "Max"]
RED_RGB = RGBColor(0xC0, 0x00, 0x00)
INK_RGB = RGBColor(0x26, 0x26, 0x26)
MEAN_OVER_MEDIAN = 5.0  # the mean is flagged when it is this many times the median


def _fmt(value: float) -> str:
    if abs(value) >= 1000:
        return f"{value:,.0f}"
    return f"{value:g}" if float(value).is_integer() else f"{value:.1f}"


def stats_table(q: pd.DataFrame) -> tuple[list[list[str]], set[tuple[int, int]]]:
    """Rows of the table and the (row, column) cells that are worth a second look.

    Rows and columns are numbered as in the slide table, header included."""
    rows, flagged = [], set()
    for r, (label, col) in enumerate(STAT_ROWS, start=1):
        v = q[col]
        values = (
            v.mean(),
            v.median(),
            v.mode().iloc[0],
            v.std(),
            v.max(),
        )
        rows.append([label] + [_fmt(x) for x in values])
        if v.median() > 0 and v.mean() >= MEAN_OVER_MEDIAN * v.median():
            flagged.add((r, 1))
    return rows, flagged


def _million(value: float) -> str:
    return f"{value / 1e6:.1f}M" if value >= 1e6 else f"{value:,.0f}"


def stats_remarks(q: pd.DataFrame) -> list[tuple[str, str]]:
    """What is special in the data, in the terms of lecture L4 (typical value, skewed or
    symmetric, outliers). Every number comes from the data of the run."""
    score, views = q["score"], q["view_count"]
    tags, comments = q["n_tags"], q["comment_count"]
    tag_mode = tags.mode().iloc[0]
    equal = tags.mean() == tags.median() == tag_mode
    return [
        (
            "Skewed distributions.",
            f"Mean far above median: score {score.mean():.1f} vs. {score.median():g}, views "
            f"{views.mean():,.0f} vs. {views.median():,.0f}.",
        ),
        (
            "Extreme outliers.",
            f"The top score is {score.max():,.0f} and the most viewed question has "
            f"{_million(views.max())} views.",
        ),
        (
            "Zero-inflated counts.",
            f"{(score == 0).mean():.1%} of questions score 0 and {(comments == 0).mean():.1%} "
            "have no comment.",
        ),
        (
            "Symmetric tag counts.",
            f"Mean, median and mode are {'all ' if equal else 'about '}{tags.median():g}.",
        ),
    ]


def _add_remarks(slide, template, remarks, left, top, width, height) -> None:
    shape = _add(slide, template, left, top, width, height)
    first = shape.text_frame.paragraphs[0]._p
    base = copy.deepcopy(first)
    for extra in list(shape.text_frame.paragraphs)[1:]:
        extra._p.getparent().remove(extra._p)
    for _ in remarks[1:]:
        first.getparent().append(copy.deepcopy(base))
    for para, (lead, text) in zip(shape.text_frame.paragraphs, remarks, strict=True):
        runs = para.runs
        for extra in runs[1:]:
            extra._r.getparent().remove(extra._r)
        para._p.append(copy.deepcopy(runs[0]._r))
        lead_run, text_run = para.runs
        lead_run.text = lead + " "
        lead_run.font.size = Pt(13)
        lead_run.font.bold = True
        lead_run.font.color.rgb = RED_RGB
        text_run.text = text
        text_run.font.size = Pt(13)
        text_run.font.bold = False
        text_run.font.color.rgb = INK_RGB
        para.space_after = Pt(6)


def stats_slide(
    prs, after: int, q: pd.DataFrame, templates: dict, title: str = "Summary statistics"
) -> None:
    layout = prs.slides[after - 1].slide_layout
    slide = prs.slides.add_slide(layout)
    for shape in list(slide.shapes):
        shape._element.getparent().remove(shape._element)
    slide.shapes._spTree.append(copy.deepcopy(templates["title"]))
    slide.shapes._spTree.append(copy.deepcopy(templates["number"]))
    _set_text(slide.shapes[0], title)
    lead = _add(slide, templates["lead"], 0.5, 0.95, 9.0, 0.4)
    _set_text(
        lead,
        f"What is a typical value, and how spread out are the {len(q):,} questions?",
        size=15,
    )
    rows, flagged = stats_table(q)
    frame = slide.shapes.add_table(
        len(rows) + 1, len(STAT_COLUMNS) + 1, Inches(0.5), Inches(1.4), Inches(9.0), Inches(2.4)
    )
    table = frame.table
    table.columns[0].width = Inches(1.9)
    for i in range(1, len(STAT_COLUMNS) + 1):
        table.columns[i].width = Inches(7.1 / len(STAT_COLUMNS))
    for r, row in enumerate([["Variable", *STAT_COLUMNS], *rows]):
        table.rows[r].height = Inches(0.38)
        for c, text in enumerate(row):
            cell = table.cell(r, c)
            cell.text = text
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = RED_RGB
            elif r % 2 == 0:
                cell.fill.fore_color.rgb = RGBColor(0xF2, 0xF0, 0xF0)
            else:
                cell.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT
            font = paragraph.runs[0].font
            font.size = Pt(12.5)
            hot = (r, c) in flagged
            font.bold = r == 0 or c == 0 or hot
            if r == 0:
                font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            elif c == 0 or hot:
                font.color.rgb = RED_RGB
            else:
                font.color.rgb = INK_RGB
    _add_remarks(slide, templates["body"], stats_remarks(q), 0.5, 4.15, 9.0, 2.0)
    note = _add(slide, templates["note"], 0.5, 6.5, 9.0, 0.35)
    _set_text(
        note,
        "Location: mean, median, mode. Scale: std (standard deviation). Red: the mean is at "
        "least 5 times the median.",
        size=9,
    )
    ids = prs.slides._sldIdLst
    element = list(ids)[-1]
    ids.remove(element)
    ids.insert(after, element)


SCATTER_W, SCATTER_H = 5.4, 4.3  # inches on the slide


def scatter_figure(q: pd.DataFrame, path: Path, sample: int = 5000, seed: int = 42) -> int:
    part = q.sample(min(sample, len(q)), random_state=seed)
    fig, ax = plt.subplots(figsize=(SCATTER_W, SCATTER_H))
    ax.scatter(
        part["view_count"].clip(lower=1),
        part["score"],
        s=7,
        alpha=0.35,
        color="#5b6f8a",
        edgecolors="none",
    )
    ax.set_xscale("log")
    ax.set_yscale("symlog", linthresh=1)
    ax.set_xticks([1, 10, 100, 1e3, 1e4, 1e5, 1e6, 1e7])
    ax.set_xticklabels(["1", "10", "100", "1k", "10k", "100k", "1M", "10M"])
    ax.set_yticks([-10, -1, 0, 1, 10, 100, 1e3, 1e4])
    ax.set_yticklabels(["-10", "-1", "0", "1", "10", "100", "1k", "10k"])
    ax.set_ylim(min(part["score"].min(), -1) * 2, part["score"].max() * 2)
    ax.set_xlabel("views (log scale)", fontsize=9, color=INK_2)
    ax.set_ylabel("score (log scale)", fontsize=9, color=INK_2)
    ax.tick_params(labelsize=8.5)
    ax.set_title(f"Score vs. views ({len(part):,} random questions)", fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return len(part)


def scatter_slide(
    prs,
    after: int,
    q: pd.DataFrame,
    fig_dir: Path,
    templates: dict,
    title: str = "Exploratory data analysis (3)",
) -> None:
    n_dots = scatter_figure(q, fig_dir / "eda_scatter_en.png")
    layout = prs.slides[after - 1].slide_layout
    slide = prs.slides.add_slide(layout)
    for shape in list(slide.shapes):
        shape._element.getparent().remove(shape._element)
    slide.shapes._spTree.append(copy.deepcopy(templates["title"]))
    slide.shapes._spTree.append(copy.deepcopy(templates["number"]))
    _set_text(slide.shapes[0], title)
    lead = _add(slide, templates["lead"], 0.5, 0.95, 9.0, 0.4)
    _set_text(lead, "Do questions with more views get a higher score?", size=15)
    slide.shapes.add_picture(
        str(fig_dir / "eda_scatter_en.png"),
        Inches(0.5),
        Inches(1.5),
        Inches(SCATTER_W),
        Inches(SCATTER_H),
    )
    one_view = int((q["view_count"] == 1).sum())
    remarks = [
        ("Positive trend.", "More views usually come with a higher score."),
        ("Wide spread.", "At the same number of views, scores still differ a lot."),
        (
            "Not a proof of cause.",
            "A question that stays online longer can collect both views and votes.",
        ),
        ("To check.", f"{one_view:,} questions have exactly 1 view (left edge)."),
    ]
    _add_remarks(slide, templates["body"], remarks, 6.1, 1.6, 3.4, 4.2)
    note = _add(slide, templates["note"], 0.5, 6.1, 9.0, 0.5)
    _set_text(
        note,
        f"Each dot is a question; {n_dots:,} of {len(q):,} are drawn at random. Both axes use a "
        "log scale because most values are small and a few are huge.",
        size=9.5,
    )
    ids = prs.slides._sldIdLst
    element = list(ids)[-1]
    ids.remove(element)
    ids.insert(after, element)


def _new_slide(prs, after: int, layout):
    """A blank slide of `layout`, moved to sit right after slide `after`."""
    slide = prs.slides.add_slide(layout)
    ids = prs.slides._sldIdLst
    element = list(ids)[-1]
    ids.remove(element)
    ids.insert(after, element)
    return slide


def hist_figure(q: pd.DataFrame, path: Path) -> dict:
    words = q["body_words"]
    shown = words[words > 0]
    bins = np.logspace(0, np.log10(shown.max() + 1), 40)
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    ax.hist(
        shown,
        bins=bins,
        weights=np.full(len(shown), 100 / len(shown)),
        color="#9aa7b8",
        edgecolor="white",
        linewidth=0.4,
    )
    ax.axvline(words.median(), color=RED, linewidth=1.6, label=f"median {words.median():g}")
    ax.axvline(
        words.mean(), color=INK, linewidth=1.2, linestyle="--", label=f"mean {words.mean():.0f}"
    )
    ax.set_xscale("log")
    ax.set_xticks([1, 10, 100, 1000])
    ax.set_xticklabels(["1", "10", "100", "1k"])
    ax.set_xlabel("words outside code (log scale)", fontsize=8.5, color=INK_2)
    ax.set_ylabel("share of questions (%)", fontsize=8.5, color=INK_2)
    ax.tick_params(labelsize=8.5)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=8)
    ax.set_title("Histogram: question body length", fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return {
        "median": float(words.median()),
        "mean": float(words.mean()),
        "zero": int((words == 0).sum()),
    }


def box_figure(q: pd.DataFrame, path: Path) -> dict:
    groups = [
        ("closed as duplicate", q.loc[q["is_closed_duplicate"], "view_count"]),
        ("other questions", q.loc[~q["is_closed_duplicate"], "view_count"]),
    ]
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    ax.boxplot(
        [g.clip(lower=1) for _, g in groups],
        tick_labels=[f"{name}\n({len(g):,})" for name, g in groups],
        showfliers=False,
        showmeans=True,
        widths=0.5,
        patch_artist=True,
        boxprops={"facecolor": "#dfe4ea", "edgecolor": "#5b6f8a"},
        medianprops={"color": RED, "linewidth": 2},
        meanprops={"marker": "D", "markerfacecolor": INK, "markeredgecolor": INK, "markersize": 4},
        whiskerprops={"color": "#5b6f8a"},
        capprops={"color": "#5b6f8a"},
    )
    ax.set_yscale("log")
    ax.set_yticks([1, 10, 100, 1e3, 1e4, 1e5])
    ax.set_yticklabels(["1", "10", "100", "1k", "10k", "100k"])
    ax.set_ylabel("views (log scale)", fontsize=8.5, color=INK_2)
    ax.tick_params(labelsize=8.5)
    ax.set_title("Box plot: views by question type", fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return {name: float(g.median()) for name, g in groups}


MAIN_TAGS = ["pandas", "django", "numpy"]


def structure_figures(q: pd.DataFrame, fig_dir: Path, sample: int = 20000, seed: int = 42) -> dict:
    from so_recommender.eda.text import svd_kmeans, tfidf

    part = q.sample(min(sample, len(q)), random_state=seed)
    matrix, vectorizer = tfidf(part["title"] + "\n" + part["body_text"])
    two_d, _, info = svd_kmeans(matrix, vectorizer, range(2, 13), 8, seed)

    label = part["tags"].map(lambda tags: next((t for t in MAIN_TAGS if t in tags), "other"))
    colors = {"pandas": SERIES[0], "django": SERIES[1], "numpy": SERIES[2], "other": "#d9d9d6"}
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    for name in ["other", *MAIN_TAGS]:
        mask = (label == name).to_numpy()
        ax.scatter(
            two_d[mask, 0],
            two_d[mask, 1],
            s=4,
            alpha=0.5,
            color=colors[name],
            edgecolors="none",
            label=name,
        )
    ax.set_xlabel("SVD component 1", fontsize=8.5, color=INK_2)
    ax.set_ylabel("SVD component 2", fontsize=8.5, color=INK_2)
    ax.tick_params(labelsize=8)
    ax.legend(fontsize=7.5, markerscale=3, loc="lower right")
    ax.set_title("SVD: text of questions in 2 dimensions", fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(fig_dir / "eda_svd_en.png", dpi=220)
    plt.close(fig)

    inertia = info["inertia_by_k"]
    ks = sorted(inertia)
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    ax.plot(ks, [inertia[k] for k in ks], "-o", color=RED, markersize=4)
    ax.set_xlabel("number of clusters k", fontsize=8.5, color=INK_2)
    ax.set_ylabel("inertia (lower = tighter clusters)", fontsize=8.5, color=INK_2)
    ax.tick_params(labelsize=8.5)
    ax.set_title("K-means: elbow method", fontsize=10, pad=6)
    fig.tight_layout()
    fig.savefig(fig_dir / "eda_elbow_en.png", dpi=220)
    plt.close(fig)

    drops = [100 * (inertia[a] - inertia[b]) / inertia[a] for a, b in zip(ks, ks[1:], strict=False)]
    biggest = sorted(info["clusters"], key=lambda c: -c["size"])
    return {
        "n": len(part),
        "terms": info["tfidf_shape"][1],
        "var2": info["svd_2d_explained_variance"],
        "drop_min": min(drops),
        "drop_max": max(drops),
        "clusters": [", ".join(c["top_terms"][:3]) for c in biggest[:4]],
    }


def l4_slides(prs, first: int, count: int, q: pd.DataFrame, fig_dir: Path) -> None:
    """Replace the `count` EDA slides that start at `first` with slides in the order of
    lecture L4: summary statistics, graphs of one variable, relationships, structure."""
    templates = _templates(prs.slides[first - 1])
    layout = prs.slides[first - 1].slide_layout
    last = first + count - 1

    # 1. Summary statistics (location, scale).
    stats_slide(prs, last, q, templates, title="EDA 1: Summary statistics")

    # 2. One variable: bar chart and histogram.
    tags = tags_figure(q, fig_dir / "eda_tags_en.png")
    hist = hist_figure(q, fig_dir / "eda_hist_en.png")
    top = ", ".join(f"{t} ({share:.0%})" for t, share in tags["top"])
    fill_slide(
        _new_slide(prs, last + 1, layout),
        templates,
        "EDA 2: Bar chart and histogram",
        "How are the values of one variable distributed?",
        [
            (
                fig_dir / "eda_tags_en.png",
                f"{tags['main_share']:.0%} of questions are tagged python",
                f"Next come {top}. Tags per question: {tags['stats']}.",
            ),
            (
                fig_dir / "eda_hist_en.png",
                "Body length is right-skewed",
                f"Median {hist['median']:g} words, mean {hist['mean']:.0f}. On a log scale the "
                f"shape is close to a bell. {hist['zero']:,} questions have no text outside code.",
            ),
        ],
        "Bar chart: relative frequency of each category (tags, without python). Histogram: "
        "distribution of a numeric variable.",
    )

    # 3. One variable over time, and one variable split by a factor.
    months = months_figure(q, fig_dir / "eda_months_en.png")
    box = box_figure(q, fig_dir / "eda_box_en.png")
    fill_slide(
        _new_slide(prs, last + 2, layout),
        templates,
        "EDA 3: Run sequence plot and box plot",
        "Does the data shift over time? Does the question type have an effect?",
        [
            (
                fig_dir / "eda_months_en.png",
                f"Most questions are from {months['peak_year']}",
                f"{months['peak_questions']:,} questions in {months['peak_year']}, the busiest "
                "full year, then a sharp drop. The crawl follows links to top questions, so this "
                "is not a random sample of Stack Overflow.",
            ),
            (
                fig_dir / "eda_box_en.png",
                "Duplicates get far fewer views",
                f"Median views: {box['closed as duplicate']:,.0f} for questions closed as "
                f"duplicate, {box['other questions']:,.0f} for the others. Many are closed "
                "before they get attention.",
            ),
        ],
        "Run sequence plot: questions per month, last unfinished month left out. Box plot: "
        "median (red), Q1 to Q3 (box), mean (diamond); outliers not drawn.",
    )

    # 4. Relationships between two variables.
    scatter_slide(prs, last + 3, q, fig_dir, templates, title="EDA 4: Scatter plot")

    # 5. Structure: dimensionality reduction and clustering.
    s = structure_figures(q, fig_dir)
    fill_slide(
        _new_slide(prs, last + 4, layout),
        templates,
        "EDA 5: Dimensionality reduction and clustering",
        "Can we extract structure from the text of the questions?",
        [
            (
                fig_dir / "eda_svd_en.png",
                "Library topic is the main split",
                f"pandas and django questions sit in different areas. Two dimensions keep only "
                f"{s['var2']:.1%} of the variance, so this is a rough view.",
            ),
            (
                fig_dir / "eda_elbow_en.png",
                "No clear elbow",
                f"Each extra cluster lowers inertia by {s['drop_min']:.1f}% to "
                f"{s['drop_max']:.1f}%: the text does not split into a few clean groups. "
                f'Largest clusters: "{s["clusters"][0]}" and "{s["clusters"][1]}".',
            ),
        ],
        f"TF-IDF of {s['n']:,} random questions ({s['terms']:,} terms, cosine similarity). "
        "SVD = singular value decomposition; k-means with k = 2 to 12.",
    )

    # Drop the old slides last: dropping first lets a new slide reuse a dropped part name.
    for _ in range(count):
        drop_slide(prs, first)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("deck")
    parser.add_argument("out")
    parser.add_argument("--drop", type=int, default=10)
    parser.add_argument("--slide", type=int, default=13)
    parser.add_argument("--clean", default="data/clean")
    parser.add_argument("--fig-dir", default=None)
    parser.add_argument(
        "--stats-only",
        action="store_true",
        help="only add the summary-statistics slide after --slide, with the shapes of slide "
        "--templates-from (for a deck whose EDA slides are already built)",
    )
    parser.add_argument("--templates-from", type=int, default=12)
    parser.add_argument(
        "--l4",
        nargs=2,
        type=int,
        metavar=("FIRST", "COUNT"),
        default=None,
        help="replace COUNT EDA slides starting at FIRST with five slides in the order of "
        "lecture L4 (statistics, bar chart and histogram, run sequence and box plot, "
        "scatter plot, SVD and k-means)",
    )
    parser.add_argument(
        "--refresh",
        type=int,
        default=None,
        help="rebuild the four EDA slides that start at this slide (figures, figures (2), "
        "summary statistics, scatter) from the current data, for a deck built earlier",
    )
    parser.add_argument(
        "--scatter",
        action="store_true",
        help="with --stats-only: add the score-vs-views scatter slide instead of the statistics slide",
    )
    parser.add_argument(
        "--replace",
        type=int,
        default=None,
        help="with --stats-only: drop this slide after the new one is added (an older statistics slide)",
    )
    args = parser.parse_args()
    q = pd.read_parquet(
        Path(args.clean) / "questions.parquet",
        columns=[
            "comment_count",
            "score",
            "tags",
            "creation_date",
            "view_count",
            "answer_count",
            "body_text",
            "title",
            "is_closed_duplicate",
        ],
    )
    q["body_words"] = q["body_text"].map(word_count)
    q["n_tags"] = q["tags"].map(len)
    fig_dir = Path(args.fig_dir or Path(args.out).parent)
    fig_dir.mkdir(parents=True, exist_ok=True)
    style.apply()
    prs = Presentation(args.deck)
    if args.l4:
        l4_slides(prs, args.l4[0], args.l4[1], q, fig_dir)
    elif args.refresh:
        first = args.refresh
        templates = _templates(prs.slides[first - 1])
        rebuild_slide(prs.slides[first - 1], q, fig_dir, templates)
        # Add the new slides after the old ones first, then drop the old ones: dropping first
        # lets a new slide take the part name of a dropped one and the saved file breaks.
        followup_slide(prs, first + 3, q, fig_dir, templates)
        stats_slide(prs, first + 4, q, templates)
        scatter_slide(prs, first + 5, q, fig_dir, templates)
        for _ in range(3):
            drop_slide(prs, first + 1)
    elif args.stats_only:
        templates = _templates(prs.slides[args.templates_from - 1])
        if args.scatter:
            scatter_slide(prs, args.slide, q, fig_dir, templates)
        else:
            stats_slide(prs, args.slide, q, templates)
        if args.replace:
            drop_slide(prs, args.replace)
    else:
        # Rebuild the EDA slide first (its number is given for the original deck), then add the
        # follow-up and statistics slides after it and drop the unwanted slide.
        templates = _templates(prs.slides[args.slide - 1])
        rebuild_slide(prs.slides[args.slide - 1], q, fig_dir, templates)
        followup_slide(prs, args.slide, q, fig_dir, templates)
        stats_slide(prs, args.slide + 1, q, templates)
        drop_slide(prs, args.drop)
    prs.save(args.out)
    print(f"saved {args.out} with {len(prs.slides)} slides")


if __name__ == "__main__":
    main()
