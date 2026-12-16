"""Input text for the two configurations, C (title + body) and C+Cm (C + the question's comments).

Both are cut with the encoder's tokenizer: C+Cm is exactly C followed by up to comment_tokens of
comments, so any difference between the two comes from the comments alone. BM25 reads the same
strings.

Comments of a question closed as a duplicate are kept only if written before it was closed:
30.6% of comments on duplicates come later and some point at the duplicate ("added answer to
dupe"), which a new question would not have (D19).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.dataset as ds

# cm_info: C+Cm without comments flagged is_low_info.
# cm_nolink: C+Cm without comments holding a [link] (a link to another Stack Exchange post): a
# commenter who posts a link has often found the original already.
VARIANTS = ("c", "cm", "cm_info", "cm_nolink")
LINK = "[link]"
COMMENT_SEP = "\n"
CONTENT_SEP = "\n\n"


def all_closing_dates(clean_dir: Path) -> pd.Series:
    """Closing date of every question closed as a duplicate, original in the clean data or not."""
    table = ds.dataset(clean_dir / "duplicate_pairs.parquet").to_table(
        columns=["duplicate_id", "closed_date"]
    )
    return table.to_pandas().groupby("duplicate_id")["closed_date"].min()


def creation_dates(clean_dir: Path) -> pd.Series:
    """question_id -> date the question was asked."""
    table = ds.dataset(clean_dir / "questions.parquet").to_table(
        columns=["question_id", "creation_date"]
    )
    return table.to_pandas().set_index("question_id")["creation_date"]


def load_questions(clean_dir: Path, include_code: bool) -> pd.DataFrame:
    """question_id, content: title and body text (and code blocks if include_code)."""
    columns = ["question_id", "title", "body_text"] + (["body_code"] if include_code else [])
    q = ds.dataset(clean_dir / "questions.parquet").to_table(columns=columns).to_pandas()
    body = q["body_text"].fillna("")
    if include_code:
        code = q["body_code"].map(lambda blocks: "\n".join(blocks) if blocks is not None else "")
        body = body.str.cat(code, sep="\n").str.strip()
    q["content"] = (q["title"].fillna("") + CONTENT_SEP + body).str.strip()
    return q[["question_id", "content"]].sort_values("question_id").reset_index(drop=True)


def load_comments(clean_dir: Path, closed: pd.Series) -> pd.DataFrame:
    """Question comments, oldest first, without those written after the question was closed.

    Returns question_id, text, is_low_info, creation_date, written_after_closure (the dropped ones
    are kept in the frame, flagged, so their number can be reported).
    """
    table = ds.dataset(clean_dir / "comments.parquet").to_table(
        columns=["comment_id", "question_id", "text", "creation_date", "is_low_info"],
        filter=ds.field("post_type") == "question",
    )
    c = table.to_pandas()
    c = c.sort_values(["question_id", "creation_date", "comment_id"]).reset_index(drop=True)
    closed_at = c["question_id"].map(closed)
    c["written_after_closure"] = closed_at.notna() & (c["creation_date"] >= closed_at)
    return c[["question_id", "text", "is_low_info", "creation_date", "written_after_closure"]]


def truncate(texts: Sequence[str], tokenizer: Any, max_tokens: int, batch: int = 2048) -> list[str]:
    """Cut each text after its first max_tokens tokens, at a token boundary of the original
    string (no decode, so spacing and case stay as written)."""
    out: list[str] = []
    for start in range(0, len(texts), batch):
        chunk = list(texts[start : start + batch])
        enc = tokenizer(
            chunk,
            add_special_tokens=False,
            truncation=True,
            max_length=max_tokens,
            return_offsets_mapping=True,
        )
        for text, offsets in zip(chunk, enc["offset_mapping"], strict=True):
            out.append(text[: offsets[-1][1]] if offsets else "")
    return out


def join_comments(
    comments: pd.DataFrame, drop_low_info: bool = False, drop_link: bool = False
) -> pd.Series:
    """question_id -> comments joined oldest first (kept comments only)."""
    keep = ~comments["written_after_closure"]
    if drop_low_info:
        keep &= ~comments["is_low_info"]
    if drop_link:
        keep &= ~comments["text"].str.contains(LINK, regex=False)
    kept = comments[keep]
    return kept.groupby("question_id")["text"].agg(COMMENT_SEP.join)


def build_texts(
    questions: pd.DataFrame,
    comments: pd.DataFrame,
    tokenizer: Any,
    content_tokens: int,
    comment_tokens: int,
) -> pd.DataFrame:
    """question_id, text_c, text_cm, text_cm_info, plus counts used in the report."""
    out = questions[["question_id"]].copy()
    content = truncate(questions["content"].tolist(), tokenizer, content_tokens)
    out["text_c"] = content
    out["content_truncated"] = [
        len(cut) < len(full) for cut, full in zip(content, questions["content"], strict=True)
    ]
    options = {"cm": {}, "cm_info": {"drop_low_info": True}, "cm_nolink": {"drop_link": True}}
    for name, kwargs in options.items():
        joined = questions["question_id"].map(join_comments(comments, **kwargs)).astype(object)
        joined = joined.where(joined.notna(), "")
        cut = truncate(joined.tolist(), tokenizer, comment_tokens)
        out[f"text_{name}"] = [
            c + CONTENT_SEP + m if m else c for c, m in zip(content, cut, strict=True)
        ]
        if name == "cm":
            out["comments_truncated"] = [
                len(m) < len(full) for m, full in zip(cut, joined, strict=True)
            ]
    kept = comments[~comments["written_after_closure"]].groupby("question_id").size()
    out["n_comments"] = out["question_id"].map(kept).fillna(0).astype("int32")
    return out


def snapshot_text(
    texts: pd.DataFrame,
    comments: pd.DataFrame,
    cutoff: pd.Timestamp,
    tokenizer: Any,
    comment_tokens: int,
) -> pd.Series:
    """C+Cm as it stood at cutoff: only comments written before cutoff (and, as in C+Cm, before
    the question was closed). texts needs question_id and text_c; returns one string per row."""
    early = comments[comments["creation_date"] < cutoff]
    joined = texts["question_id"].map(join_comments(early)).astype(object)
    joined = joined.where(joined.notna(), "")
    cut = truncate(joined.tolist(), tokenizer, comment_tokens)
    return pd.Series(
        [c + CONTENT_SEP + m if m else c for c, m in zip(texts["text_c"], cut, strict=True)],
        index=texts.index,
    )


def text_stats(texts: pd.DataFrame, comments: pd.DataFrame) -> dict[str, Any]:
    has = texts["n_comments"] > 0
    return {
        "questions": int(len(texts)),
        "question_comments": int(len(comments)),
        "comments_dropped_written_after_closure": int(comments["written_after_closure"].sum()),
        "questions_with_comments_used": int(has.sum()),
        "content_truncated": int(texts["content_truncated"].sum()),
        "comments_truncated_among_with_comments": int(texts.loc[has, "comments_truncated"].sum()),
        "questions_where_cm_info_differs_from_cm": int(
            (texts["text_cm"] != texts["text_cm_info"]).sum()
        ),
        "questions_where_cm_nolink_differs_from_cm": int(
            (texts["text_cm"] != texts["text_cm_nolink"]).sum()
        ),
    }


# Document text for the time check: C+Cm with only the comments written before the test period
# starts. Every test query asked after that date then sees no comment from its future on the
# documents (C+Cm, built once for the whole corpus, uses all of them). Not trained on.
DOC_SNAPSHOT = "cm_docsnap"
TEXT_VARIANTS = VARIANTS + (DOC_SNAPSHOT,)

# Mixed variants split the effect of comments by side: cmq gives comments to the query only
# (documents as C), cmd to the documents only (query as C). cm_snap and cmd_snap are cm and cmd
# with the documents' comments cut at the test start. variant -> (query side, doc side).
MIXED = {
    "cmq": ("cm", "c"),
    "cmd": ("c", "cm"),
    "cm_snap": ("cm", DOC_SNAPSHOT),
    "cmd_snap": ("c", DOC_SNAPSHOT),
}
ALL_VARIANTS = VARIANTS + tuple(MIXED)


def sides(variant: str) -> tuple[str, str]:
    """(query text variant, document text variant)."""
    if variant in MIXED:
        return MIXED[variant]
    text_column(variant)
    return variant, variant


def text_column(variant: str) -> str:
    if variant not in TEXT_VARIANTS:
        raise ValueError(f"unknown variant {variant!r}, expected one of {TEXT_VARIANTS}")
    return f"text_{variant}"
