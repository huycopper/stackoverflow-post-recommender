"""Evidence for the cleaning decisions (part B of the EDA).

Everything here is computed from reports/cleaning_stats.json (written by the cleaning pipeline)
and from data/clean, so nothing is typed by hand and a re-run on more data refreshes it all.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

from .style import INK_2, OTHER, SERIES, footnote, save

ENTITY = {"question": "question", "answer": "answer", "comment": "comment"}
STEP = {
    "dedup": "Remove repeated records",
    "normalize": "Normalize (drop invalid rows)",
    "quality": "Quality filter",
    "leaky_comments": "Drop answer-leaking comments",
    "repeats": "Drop repeated comments in a post",
    "orphans": "Drop orphan rows",
}
REMOVAL_LABEL = {
    ("question", "quality", "SCORE_TOO_LOW"): "Question: low score",
    ("question", "quality", "DUPLICATE_TEXT"): "Question: exact repost",
    ("question", "normalize", None): "Question: invalid row",
    ("answer", "normalize", None): "Answer: invalid row",
    ("answer", "orphans", None): "Answer: question removed",
    ("comment", "normalize", None): "Comment: link only",
    ("comment", "leaky_comments", None): "Comment: leaks the answer",
    ("comment", "repeats", None): "Comment: repeated in post",
    ("comment", "orphans", None): "Comment: post removed",
}
# What each issue code means and what the pipeline does about it.
MODIFIED = {
    "HTML_ENTITY_DECODED": "Decode HTML entities in title",
    "TAG_SYNONYM_REPLACED": "Replace synonym tags",
    "SO_LINK_REPLACED": "Replace links to other posts with [link]",
    "DUPLICATE_BANNER_REMOVED": "Remove Possible Duplicate banner from body",
}
FLAGGED = {
    "CLOSED_NOT_AS_DUPLICATE": "Closed for a reason other than duplicate",
    "VALUE_DOES_NOT_EXIST": "Author deleted their account",
    "SHORT_TEXT": "Short body",
    "CODE_ONLY": "Body is only code",
    "IS_LOW_INFO": "Low-information comment (is_low_info)",
}
REJECTED = {"ONLY_LINK": "Comment with only a link (dropped)"}


def load_stats(path: Path) -> dict[str, Any] | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def flow_table(stats: dict[str, Any]) -> list[dict[str, Any]]:
    """Rows in, out and removed at every cleaning step."""
    rows = []
    for s in stats["steps"]:
        rows.append(
            {
                "entity": ENTITY.get(s["entity"], s["entity"]),
                "step": STEP.get(s["step"], s["step"]),
                "rows_in": s["rows_in"],
                "rows_out": s["rows_out"],
                "removed": s["rows_removed"],
                "share": s["rows_removed"] / s["rows_in"] if s["rows_in"] else 0.0,
            }
        )
    return rows


def removals(stats: dict[str, Any]) -> tuple[list[dict[str, Any]], int, int]:
    """Rows removed per reason, without the record-level dedup (it removes repeated API copies,
    not bad data, and would dwarf everything else).

    Returns (reasons sorted by size, rows removed by dedup, rows removed in total).
    """
    out: list[dict[str, Any]] = []
    dedup = total = 0
    for s in stats["steps"]:
        total += s["rows_removed"]
        if s["step"] == "dedup":
            dedup += s["rows_removed"]
            continue
        if s["rows_removed"] == 0:
            continue
        entity, step = s["entity"], s["step"]
        split = {r: n for r, n in s["reasons"].items() if (entity, step, r) in REMOVAL_LABEL}
        if split:  # reasons that do not overlap: one bar each
            out += [
                {"label": REMOVAL_LABEL[(entity, step, r)], "rows": n} for r, n in split.items()
            ]
        else:
            label = REMOVAL_LABEL.get((entity, step, None), f"{ENTITY[entity]}: {step}")
            out.append({"label": label, "rows": s["rows_removed"]})
    return sorted(out, key=lambda r: -r["rows"]), dedup, total


def operations(stats: dict[str, Any]) -> list[dict[str, Any]]:
    """Fields rewritten, rows flagged but kept, and rows dropped (per-field issue counts)."""
    rows: list[dict[str, Any]] = []
    for entity, fields in stats.get("field_issues", {}).items():
        for field, codes in fields.items():
            for code, n in codes.items():
                if code in MODIFIED:
                    kind, what = "modified", MODIFIED[code]
                elif code in REJECTED:
                    kind, what = "dropped", REJECTED[code]
                elif code in FLAGGED:
                    kind, what = "flagged", FLAGGED[code]
                else:
                    continue
                rows.append(
                    {
                        "entity": ENTITY.get(entity, entity),
                        "field": field,
                        "what": what,
                        "kind": kind,
                        "rows": n,
                    }
                )
    low = stats.get("low_info_comments", {}).get("flagged")
    if low:
        rows.append(
            {
                "entity": ENTITY["comment"],
                "field": "is_low_info",
                "what": FLAGGED["IS_LOW_INFO"],
                "kind": "flagged",
                "rows": low,
            }
        )
    return sorted(rows, key=lambda r: (r["kind"], -r["rows"]))


def low_info_counts(comments: pd.DataFrame) -> pd.DataFrame:
    """Flagged comments per reason and per kind of comment (a comment can have several reasons)."""
    flagged = comments[comments["is_low_info"]]
    long = flagged[["post_type", "low_info_reasons"]].explode("low_info_reasons")
    table = long.groupby(["low_info_reasons", "post_type"]).size().unstack(fill_value=0)
    for kind in ("question", "answer"):
        if kind not in table:
            table[kind] = 0
    return table.assign(total=table.sum(axis=1)).sort_values("total", ascending=False)


def low_info_share(comments: pd.DataFrame) -> dict[str, float]:
    return {
        kind: float(comments.loc[comments["post_type"] == kind, "is_low_info"].mean())
        for kind in ("question", "answer")
    }


# ------------------------------------------------------------------ figures


def removals_chart(stats: dict[str, Any], path: Path) -> str:
    items, dedup, total = removals(stats)
    items = items[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.barh([i["label"] for i in items], [i["rows"] for i in items], color=SERIES[0], height=0.65)
    ax.grid(axis="y", visible=False)
    peak = max(i["rows"] for i in items)
    for y, i in enumerate(items):
        ax.text(i["rows"], y, f" {i['rows']:,}", va="center", fontsize=8, color=INK_2)
    ax.set_xlim(0, peak * 1.15)
    ax.set_title("Rows removed, by reason")
    ax.set_xlabel("rows")
    share = dedup / total if total else 0.0
    footnote(
        fig,
        f"Record dedup not drawn: it removes {dedup:,} rows "
        f"({share:.1%} of all removed rows), "
        "copies returned again by the API, not bad data.",
    )
    return save(fig, path)


def score_profile_chart(stats: dict[str, Any], path: Path) -> str | None:
    """Per score: share closed as duplicate / closed for another reason / not closed."""
    groups = stats.get("score_profile", {}).get("groups", [])
    if not groups or "dropped" not in groups[0]:
        return None
    groups = groups[::-1]  # most negative on the left
    labels = [f"{g['score_group']}\nn = {g['questions']:,}" for g in groups]
    dup = [g["closed_duplicate_share"] * 100 for g in groups]
    other = [g["closed_other_share"] * 100 for g in groups]
    opened = [100 - a - b for a, b in zip(dup, other, strict=True)]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.bar(labels, dup, color=SERIES[1], label="closed as duplicate")
    ax.bar(labels, other, bottom=dup, color=SERIES[3], label="closed for another reason")
    ax.bar(
        labels,
        opened,
        bottom=[a + b for a, b in zip(dup, other, strict=True)],
        color=OTHER,
        label="not closed",
    )
    for x, (a, b) in enumerate(zip(dup, other, strict=True)):
        if a >= 5:
            ax.text(x, a / 2, f"{a:.0f}%", ha="center", va="center", fontsize=8)
        if b >= 5:
            ax.text(x, a + b / 2, f"{b:.0f}%", ha="center", va="center", fontsize=8)
    for x, g in enumerate(groups):
        if g["dropped"]:
            ax.text(x, 102, "dropped", ha="center", fontsize=8, color=INK_2)
    ax.set_ylim(0, 110)
    ax.set_ylabel("% of questions with this score")
    ax.set_xlabel("question score")
    ax.tick_params(axis="x", labelsize=8)
    ax.set_title("How questions are closed, by score", pad=26)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=8)
    footnote(
        fig,
        "Computed before the filter (the low-score groups are gone after it). The threshold is "
        "min_question_score in config/clean.toml.",
    )
    return save(fig, path)


def leaky_patterns_chart(stats: dict[str, Any], path: Path) -> str | None:
    step = next((s for s in stats["steps"] if s["step"] == "leaky_comments"), None)
    if not step or not step["reasons"]:
        return None
    items = sorted(step["reasons"].items(), key=lambda kv: kv[1])
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.barh([k for k, _ in items], [v for _, v in items], color=SERIES[1], height=0.6)
    ax.grid(axis="y", visible=False)
    peak = max(v for _, v in items)
    for y, (_, v) in enumerate(items):
        ax.text(v, y, f" {v:,}", va="center", fontsize=8, color=INK_2)
    ax.set_xlim(0, peak * 1.15)
    ax.set_title("Answer-leaking comments dropped, by pattern")
    ax.set_xlabel("comments matching the pattern")
    footnote(
        fig,
        f"{step['rows_removed']:,} comments dropped in total; a comment can match several "
        "patterns, so the bars add up to more.",
    )
    return save(fig, path)


def low_info_chart(comments: pd.DataFrame, path: Path) -> str | None:
    if "is_low_info" not in comments or not comments["is_low_info"].any():
        return None
    table = low_info_counts(comments)[::-1]
    share = low_info_share(comments)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(
        table.index,
        table["question"],
        color=SERIES[0],
        height=0.65,
        label="on questions (used in C+Cm)",
    )
    ax.barh(
        table.index,
        table["answer"],
        left=table["question"],
        color=OTHER,
        height=0.65,
        label="on answers",
    )
    ax.grid(axis="y", visible=False)
    for y, total in enumerate(table["total"]):
        ax.text(total, y, f" {total:,}", va="center", fontsize=8, color=INK_2)
    ax.set_xlim(0, table["total"].max() * 1.15)
    ax.set_title("Low-information comments (is_low_info), by reason")
    ax.set_xlabel("comments")
    ax.legend(loc="lower right", fontsize=8)
    footnote(
        fig,
        f"Flagged: {share['question']:.1%} of comments on questions, {share['answer']:.1%} on "
        "answers. A comment can have several reasons. Flagged only, not dropped; the effect on "
        "models is not measured.",
    )
    return save(fig, path)


# ------------------------------------------------------------------ tables


def _md(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def _n(x: int) -> str:
    return f"{x:,}"


def _pct(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f}%"


def tables_markdown(stats: dict[str, Any], link_leak: dict[str, Any] | None) -> str:
    """Markdown tables for the report, regenerated on every run."""
    parts = ["# Tables generated from the data of the run\n"]
    parts.append(f"Source: `cleaning_stats.json` (run finished {stats.get('finished_at', '?')}).\n")
    parts.append("## Rows through each cleaning step\n")
    parts.append(
        _md(
            ["Entity", "Step", "In", "Out", "Removed", "Removed / in"],
            [
                [
                    r["entity"],
                    r["step"],
                    _n(r["rows_in"]),
                    _n(r["rows_out"]),
                    _n(r["removed"]),
                    _pct(r["share"], 2),
                ]
                for r in flow_table(stats)
            ],
        )
    )
    parts.append("\n\n## Row-level operations: modified, flagged, dropped\n")
    parts.append(
        _md(
            ["Operation", "Entity", "What", "Rows"],
            [[r["kind"], r["entity"], r["what"], _n(r["rows"])] for r in operations(stats)],
        )
    )
    if link_leak:
        parts.append("\n\n## Comments linking straight to the original (scripts/link_leak.py)\n")
        hit, total = link_leak["duplicates_with_leak"], link_leak["duplicates"]
        parts.append(
            f"{_n(hit)} of {_n(total)} questions closed as duplicates ({_pct(hit / total)}) have a "
            "comment linking to their own original.\n"
        )
        examples = link_leak.get("examples", [])
        if examples:
            parts.append(
                _md(
                    ["Raw comment (HTML)", "After cleaning"],
                    [
                        [e["raw"].replace("|", "\\|"), e["clean"].replace("|", "\\|")]
                        for e in examples
                    ],
                )
            )
    return "\n".join(parts) + "\n"
