import re

import pandas as pd

from so_recommender.models.contrastive import text as tx


class WordTokenizer:
    """Stands in for a Hugging Face tokenizer: one token per word, with character offsets."""

    def __call__(self, texts, add_special_tokens, truncation, max_length, return_offsets_mapping):
        offsets = [[m.span() for m in re.finditer(r"\S+", t)][:max_length] for t in texts]
        return {"offset_mapping": offsets}


def test_truncate_keeps_original_spacing():
    out = tx.truncate(["a  b\nc d", "", "x"], WordTokenizer(), 3)
    assert out == ["a  b\nc", "", "x"]


def test_join_comments_skips_after_closure_and_low_info():
    c = pd.DataFrame(
        {
            "question_id": [1, 1, 1],
            "text": ["one", "two", "three"],
            "is_low_info": [False, True, False],
            "written_after_closure": [False, False, True],
        }
    )
    assert tx.join_comments(c, drop_low_info=False)[1] == "one\ntwo"
    assert tx.join_comments(c, drop_low_info=True)[1] == "one"


def test_join_comments_can_drop_links():
    c = pd.DataFrame(
        {
            "question_id": [1, 1],
            "text": ["see [link]", "two"],
            "is_low_info": [False, False],
            "written_after_closure": [False, False],
        }
    )
    assert tx.join_comments(c, drop_link=True)[1] == "two"


def test_build_texts_cm_is_c_plus_comments():
    q = pd.DataFrame({"question_id": [1, 2], "content": ["t1\n\nw1 w2 w3", "t2\n\nb"]})
    c = pd.DataFrame(
        {
            "question_id": [1],
            "text": ["c1 c2 c3"],
            "is_low_info": [True],
            "written_after_closure": [False],
        }
    )
    t = tx.build_texts(q, c, WordTokenizer(), content_tokens=3, comment_tokens=2).set_index(
        "question_id"
    )
    assert t.at[1, "text_c"] == "t1\n\nw1 w2"
    assert t.at[1, "text_cm"] == "t1\n\nw1 w2\n\nc1 c2"
    assert t.at[1, "text_cm_info"] == t.at[1, "text_c"]  # its only comment is low-info
    assert t.at[2, "text_cm"] == t.at[2, "text_c"]  # no comments
    assert t.at[1, "text_cm_nolink"] == t.at[1, "text_cm"]  # no link in its comment
    assert bool(t.at[1, "content_truncated"]) and bool(t.at[1, "comments_truncated"])
    assert t.at[1, "n_comments"] == 1 and t.at[2, "n_comments"] == 0


def test_snapshot_text_keeps_only_comments_before_cutoff():
    texts = pd.DataFrame({"question_id": [1, 2], "text_c": ["one", "two"]})
    day = pd.Timestamp("2023-07-06", tz="UTC")
    c = pd.DataFrame(
        {
            "question_id": [1, 1, 1, 2],
            "text": ["early", "late", "closed", "after"],
            "is_low_info": [False, False, False, False],
            "creation_date": [day - pd.Timedelta(days=1), day, day - pd.Timedelta(days=2), day],
            "written_after_closure": [False, False, True, False],
        }
    )
    out = tx.snapshot_text(texts, c, day, WordTokenizer(), comment_tokens=5)
    assert out.tolist() == ["one" + tx.CONTENT_SEP + "early", "two"]


def test_snapshot_variants_read_the_snapshot_on_the_document_side():
    assert tx.sides("cm_snap") == ("cm", tx.DOC_SNAPSHOT)
    assert tx.sides("cmd_snap") == ("c", tx.DOC_SNAPSHOT)
    assert tx.text_column(tx.DOC_SNAPSHOT) == "text_cm_docsnap"
