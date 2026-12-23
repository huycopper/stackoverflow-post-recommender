"""Where and why the fine-tuned model misses the original (test split).

    uv run --group model --group eda python scripts/model_error_analysis.py sample
    uv run --group model --group eda python scripts/model_error_analysis.py summary

`sample` draws a fixed random sample of queries whose original is outside the top 10 and writes
it to data/model/errors_sample.csv for reading. The category given to each query goes into
reports/model/error_labels.csv (query_id, category). `summary` counts those categories and adds
figures over all test queries: where the original is ranked, and MRR@10 by properties of the pair.
"""

from __future__ import annotations

import argparse
import json

import pandas as pd
from model_examples import MISS, best_rank

from so_recommender.eda.pairs import shared_words, title_words
from so_recommender.models.contrastive.config import ModelConfig, load_config
from so_recommender.models.contrastive.text import creation_dates

SEEDS = (13, 42, 87)
TOP = 3
CATEGORIES = {
    "label_gap": "a top-3 result asks the same thing; the label lists another post",
    "near_topic": "the top 3 share the library or topic but not the problem",
    "missing_text": "the cause is in the code, error text or screenshot that the input leaves out",
    "other_wording": "the original states the rule or cause in words the query does not use",
    "weak_label": "the linked original covers only a side issue of the query",
}


def load(cfg: ModelConfig):
    labels = pd.read_parquet(cfg.out_dir / "labels.parquet")
    labels = labels[labels["split"] == "test"].set_index("duplicate_id")
    texts = pd.read_parquet(cfg.out_dir / "texts.parquet", columns=["question_id", "text_c"])
    return labels, texts.set_index("question_id")["text_c"]


def rankings(cfg: ModelConfig, system: str, variant: str) -> pd.Series:
    path = cfg.rankings_dir / f"{system}__{variant}__test.parquet"
    return pd.read_parquet(path).set_index("query_id")["ranked_ids"]


def ranks(cfg: ModelConfig, labels: pd.DataFrame, system: str, variant: str) -> pd.Series:
    ranked = rankings(cfg, system, variant)
    return pd.Series(
        {
            q: best_rank(list(ranked[q]), rel, ign)
            for q, rel, ign in zip(labels.index, labels["relevant"], labels["ignore"], strict=True)
        }
    )


def cmd_sample(cfg: ModelConfig, n: int) -> None:
    labels, texts = load(cfg)
    rank = ranks(cfg, labels, "e5_ft_s13", "cm")
    missed = rank[rank > 10].sample(n, random_state=0)
    ranked = rankings(cfg, "e5_ft_s13", "cm")
    rows = []
    for q, r in missed.items():
        skip = set(labels.at[q, "ignore"])
        top = [d for d in ranked[q] if d not in skip][:TOP]
        rows.append(
            {
                "query_id": q,
                "rank": r if r < MISS else ">100",
                "query": texts[q],
                "originals": " || ".join(texts[o][:260] for o in labels.at[q, "relevant"]),
                **{f"top{i + 1}": texts[d][:200] for i, d in enumerate(top)},
                "original_ids": " ".join(map(str, labels.at[q, "relevant"])),
                "top_ids": " ".join(map(str, top)),
            }
        )
    out = cfg.out_dir / "errors_sample.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"{len(missed)} of {(rank > 10).sum()} missed queries -> {out}")


def by_group(frame: pd.DataFrame, column: str) -> dict:
    grouped = frame.groupby(column, observed=True)
    return {
        str(k): {
            "queries": int(len(g)),
            "zero_shot_c": round(float(g["zero_c"].mean()), 4),
            "fine_tuned_c": round(float(g["ft_c"].mean()), 4),
            "fine_tuned_cm": round(float(g["ft_cm"].mean()), 4),
        }
        for k, g in grouped
    }


def cmd_summary(cfg: ModelConfig) -> None:
    labels, texts = load(cfg)

    def rr(rank: pd.Series) -> pd.Series:
        return (1 / rank).where(rank <= 10, 0.0)

    frame = pd.DataFrame(index=labels.index)
    rank_cm = [ranks(cfg, labels, f"e5_ft_s{s}", "cm") for s in SEEDS]
    frame["ft_cm"] = sum(rr(r) for r in rank_cm) / len(SEEDS)
    frame["ft_c"] = sum(rr(ranks(cfg, labels, f"e5_ft_s{s}", "c")) for s in SEEDS) / len(SEEDS)
    frame["zero_c"] = rr(ranks(cfg, labels, "e5_zero", "c"))

    words = texts.map(lambda t: title_words(t.split("\n", 1)[0]))
    pair = pd.DataFrame(
        {
            "duplicate_id": labels.index,
            "original_id": labels["relevant"].map(lambda r: r[0]).to_numpy(),
        }
    )
    frame["title_words_in_common"] = pd.cut(
        shared_words(pair, words).to_numpy(), [-1, 0, 1, 2, 99], labels=["0", "1", "2", "3+"]
    )
    train = pd.read_parquet(cfg.out_dir / "pairs_train.parquet")
    seen = train["original_id"].value_counts()
    frame["training_pairs_of_original"] = pd.cut(
        labels["relevant"].map(lambda r: max(seen.get(o, 0) for o in r)),
        [-1, 0, 4, 19, 99, 10**6],
        labels=["0", "1-4", "5-19", "20-99", "100+"],
    )
    frame["query_words"] = pd.cut(
        texts[labels.index].str.split().map(len),
        [0, 50, 100, 200, 10**6],
        labels=["<=50", "51-100", "101-200", ">200"],
    )
    asked = creation_dates(cfg.clean_dir)
    gap = (pair["duplicate_id"].map(asked) - pair["original_id"].map(asked)).dt.days / 365.25
    frame["years_after_original"] = pd.cut(
        gap.to_numpy(), [-100, 2, 5, 10, 100], labels=["<2", "2-5", "5-10", ">10"]
    )
    edges, names = [0, 1, 10, 100, MISS], ["1", "2-10", "11-100", ">100"]
    where = [
        pd.cut(r, edges, labels=names).value_counts(normalize=True).reindex(names) for r in rank_cm
    ]
    out = {
        "test_queries": int(len(labels)),
        "rank_of_original_fine_tuned_cm": {
            k: round(float(v), 4) for k, v in (sum(where) / len(where)).items()
        },
        "mrr@10_by": {
            c: by_group(frame, c)
            for c in (
                "title_words_in_common",
                "training_pairs_of_original",
                "query_words",
                "years_after_original",
            )
        },
    }
    label_file = cfg.reports_dir / "error_labels.csv"
    if label_file.exists():
        given = pd.read_csv(label_file)
        unknown = set(given["category"]) - set(CATEGORIES)
        if unknown:
            raise ValueError(f"unknown categories: {sorted(unknown)}")
        counts = given["category"].value_counts()
        out["read_by_hand"] = {
            "queries": int(len(given)),
            "categories": {k: int(counts.get(k, 0)) for k in CATEGORIES},
            "meaning": CATEGORIES,
        }
    path = cfg.reports_dir / "error_analysis.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["sample", "summary"])
    parser.add_argument("--config", default="config/model.toml")
    parser.add_argument("--n", type=int, default=100)
    args = parser.parse_args()
    cfg = load_config(args.config)
    cmd_sample(cfg, args.n) if args.command == "sample" else cmd_summary(cfg)


if __name__ == "__main__":
    main()
