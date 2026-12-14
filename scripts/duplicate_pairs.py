"""Export every duplicate pair (closed-as-duplicate question -> its original) from the raw store.

The clean tables have no duplicate pairs (decisions.md, D13), but the mapping is still in
`closed_details.original_questions` of data/raw. This reads it and writes a reference table for
whoever trains or evaluates a model on duplicates:

    uv run --group eda python scripts/duplicate_pairs.py

It writes data/clean/duplicate_pairs.parquet, next to the other clean tables.

One row per (duplicate_id, original_id). A question closed against several originals gives
several rows. `duplicate_in_clean` and `original_in_clean` say whether each end survived the
cleaning (data/clean/questions.parquet), so a pair is usable only when both are true. The file
is a reference list only: it does not split train/validation/test.

Needs data/raw and data/clean. Re-run it when either grows.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

ENDPOINTS = ("questions", "questions_linked", "questions_by_id")
# Same list as [duplicates].closed_reasons in config/clean.toml: "exact duplicate" is the old name
# (until about 2013) of "Duplicate".
DUPLICATE_REASONS = {"Duplicate", "exact duplicate"}


def raw_items(raw_dir: Path, endpoint: str):
    for path in sorted((raw_dir / endpoint).glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                record = json.loads(line)
                for item in record["response"].get("items", []):
                    yield record["fetched_at"], item


def latest_closed_details(raw_dir: Path) -> dict[int, dict]:
    """For each question, the closed_details of its most recent copy (as the cleaning does)."""
    latest: dict[int, tuple[str, dict]] = {}
    for endpoint in ENDPOINTS:
        for fetched_at, item in raw_items(raw_dir, endpoint):
            question_id = item["question_id"]
            if question_id not in latest or fetched_at >= latest[question_id][0]:
                latest[question_id] = (fetched_at, item)
    return {
        question_id: {
            "closed_reason": item.get("closed_reason"),
            "originals": (item.get("closed_details") or {}).get("original_questions") or [],
            "closed_date": item.get("closed_date"),
        }
        for question_id, (_, item) in latest.items()
    }


def build_pairs(raw_dir: Path, clean_dir: Path) -> pd.DataFrame:
    details = latest_closed_details(raw_dir)
    questions = pd.read_parquet(
        clean_dir / "questions.parquet", columns=["question_id", "title", "tags", "link"]
    ).set_index("question_id")
    raw_titles = {}
    rows = []
    for duplicate_id, d in details.items():
        if d["closed_reason"] not in DUPLICATE_REASONS:
            continue
        for original in d["originals"]:
            original_id = original["question_id"]
            raw_titles[original_id] = original.get("title")
            rows.append(
                {
                    "duplicate_id": duplicate_id,
                    "original_id": original_id,
                    "original_title_raw": original.get("title"),
                    "duplicate_in_clean": duplicate_id in questions.index,
                    "original_in_clean": original_id in questions.index,
                    "closed_date": d["closed_date"],
                }
            )
    pairs = pd.DataFrame(rows)
    pairs["both_in_clean"] = pairs["duplicate_in_clean"] & pairs["original_in_clean"]
    pairs["n_originals"] = pairs.groupby("duplicate_id")["original_id"].transform("count")
    pairs["n_duplicates_of_original"] = pairs.groupby("original_id")["duplicate_id"].transform(
        "count"
    )
    pairs["closed_date"] = pd.to_datetime(pairs["closed_date"], unit="s", utc=True)
    pairs = pairs.drop(columns=["original_title_raw"])
    return pairs.sort_values(["original_id", "duplicate_id"]).reset_index(drop=True)


def summary(pairs: pd.DataFrame) -> dict:
    usable = pairs[pairs["both_in_clean"]]
    return {
        "pairs": int(len(pairs)),
        "pairs_both_in_clean": int(len(usable)),
        "duplicate_questions": int(pairs["duplicate_id"].nunique()),
        "distinct_originals": int(pairs["original_id"].nunique()),
        "usable_duplicate_questions": int(usable["duplicate_id"].nunique()),
        "usable_distinct_originals": int(usable["original_id"].nunique()),
        "duplicates_with_several_originals": int(
            pairs.loc[pairs["n_originals"] > 1, "duplicate_id"].nunique()
        ),
        "max_duplicates_of_one_original": int(pairs["n_duplicates_of_original"].max()),
        "originals_with_2_or_more_duplicates": int(
            usable.loc[usable["n_duplicates_of_original"] >= 2, "original_id"].nunique()
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw-dir", default=str(ROOT / "data/raw"))
    parser.add_argument("--clean-dir", default=str(ROOT / "data/clean"))
    parser.add_argument("--out", default=str(ROOT / "data/clean/duplicate_pairs.parquet"))
    args = parser.parse_args()
    pairs = build_pairs(Path(args.raw_dir), Path(args.clean_dir))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pairs.to_parquet(out, index=False)
    print(json.dumps(summary(pairs), indent=2))
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
