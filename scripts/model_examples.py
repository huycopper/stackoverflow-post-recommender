"""Queries where adding comments moved the original the most, for reading by hand.

python scripts/model_examples.py --system e5_zero [--n 10] [--split test]
    [--out reports/model/examples_e5_zero.md]

For each query: rank of its best original with C and with C+Cm (filtered setting), the query's
C+Cm text and the original's title. Written as Markdown for the report's error analysis.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from so_recommender.models.contrastive.config import load_config
from so_recommender.models.contrastive.metrics import filtered

MISS = 10_000  # rank given when the original is not in the stored top list


def best_rank(ranking: list[int], relevant: list[int], ignore: list[int]) -> int:
    ranked = filtered(ranking, ignore)
    hits = [i for i, doc in enumerate(ranked) if doc in set(relevant)]
    return hits[0] + 1 if hits else MISS


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/model.toml")
    parser.add_argument("--system", required=True)
    parser.add_argument("--split", default="test")
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--out")
    args = parser.parse_args()
    cfg = load_config(args.config)

    labels = pd.read_parquet(cfg.out_dir / "labels.parquet")
    labels = labels[labels["split"] == args.split].set_index("duplicate_id")
    texts = pd.read_parquet(
        cfg.out_dir / "texts.parquet", columns=["question_id", "text_c", "text_cm", "n_comments"]
    )
    texts = texts.set_index("question_id")
    ranks = {}
    for variant in ("c", "cm"):
        path = cfg.rankings_dir / f"{args.system}__{variant}__{args.split}.parquet"
        r = pd.read_parquet(path).set_index("query_id")["ranked_ids"]
        ranks[variant] = pd.Series(
            {
                q: best_rank(list(r[q]), labels.at[q, "relevant"], labels.at[q, "ignore"])
                for q in labels.index
            }
        )
    df = pd.DataFrame(ranks)
    df = df[texts.loc[df.index, "n_comments"].to_numpy() > 0]
    df["gain"] = df["c"] - df["cm"]  # positive: comments moved the original up

    lines = [
        f"# {args.system}: câu gốc lên hoặc xuống hạng nhiều nhất khi thêm comment",
        "",
        f"{len(df)} query có comment. Hạng {MISS} nghĩa là không có trong top lưu lại.",
        "",
    ]
    for title, part in (
        ("Comment giúp", df.nlargest(args.n, "gain")),
        ("Comment làm hại", df.nsmallest(args.n, "gain")),
    ):
        lines += [f"## {title}", ""]
        for q, row in part.iterrows():
            orig = labels.at[q, "relevant"][0]
            query_text = texts.at[q, "text_cm"]
            comments = query_text[len(texts.at[q, "text_c"]) :].strip()
            lines += [
                f"### Query {q}: hạng {row['c']} → {row['cm']}",
                "",
                f"- Tiêu đề query: {texts.at[q, 'text_c'].splitlines()[0]}",
                f"- Câu gốc {orig}: {texts.at[orig, 'text_c'].splitlines()[0]}",
                f"- Comment: {comments[:600]}",
                "",
            ]
    out = Path(args.out or cfg.reports_dir / f"examples_{args.system}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
