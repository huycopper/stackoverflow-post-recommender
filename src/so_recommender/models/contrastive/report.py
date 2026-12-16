"""Score every ranking of a split and compare C with C+Cm.

Rankings are files rankings/{system}__{variant}__{split}.parquet. Systems ending in _s<seed>
are runs of one model with different seeds: the report gives their mean and standard deviation,
and the paired bootstrap uses each query's metric averaged over the seeds.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from .config import ModelConfig
from .metrics import paired_bootstrap, score_rankings
from .text import creation_dates

COMPARED = ("mrr@10", "recall@1", "recall@10", "ndcg@10")
_SEED = re.compile(r"_s\d+$")


def ranking_files(rankings_dir: Path, split: str) -> list[tuple[str, str, Path]]:
    out = []
    for path in sorted(rankings_dir.glob(f"*__{split}.parquet")):
        system, variant, _ = path.stem.split("__")
        out.append((system, variant, path))
    return out


def subgroups(
    labels: pd.DataFrame,
    texts: pd.DataFrame,
    train_pairs: pd.DataFrame,
    asked: pd.Series | None = None,
    cutoff: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Per query: has_comments (any comment kept for C+Cm), original_seen (one of its originals
    appears in a training pair) and asked_after_cutoff (asked on or after the document snapshot
    date, so the snapshot holds no comment written after the query; False without a cutoff)."""
    n_comments = texts.set_index("question_id")["n_comments"]
    seen = set(train_pairs["duplicate_id"]) | set(train_pairs["original_id"])
    ids = labels["duplicate_id"]
    after = (
        (ids.map(asked) >= cutoff).to_numpy()
        if asked is not None and cutoff is not None
        else [False] * len(ids)
    )
    return pd.DataFrame(
        {
            "query_id": ids.to_numpy(),
            "has_comments": ids.map(n_comments).fillna(0).to_numpy() > 0,
            "original_seen": labels["relevant"]
            .map(lambda rel: any(r in seen for r in rel))
            .to_numpy(),
            "asked_after_cutoff": after,
        }
    )


def build_report(cfg: ModelConfig, split: str = "test") -> dict:
    out = cfg.out_dir
    all_labels = pd.read_parquet(out / "labels.parquet")
    labels = all_labels[all_labels["split"] == split].reset_index(drop=True)
    texts = pd.read_parquet(out / "texts.parquet", columns=["question_id", "n_comments"])
    # Document snapshot date = test start (see the snapshot command).
    cutoff = all_labels.loc[all_labels["split"] == "test", "closed_date"].min()
    # The Colab bundle carries no clean data: the report then skips the asked_after_cutoff group.
    has_clean = (cfg.clean_dir / "questions.parquet").exists()
    groups = subgroups(
        labels,
        texts,
        pd.read_parquet(out / "pairs_train.parquet"),
        creation_dates(cfg.clean_dir) if has_clean else None,
        cutoff,
    )
    ks = cfg.eval["ks"]

    per_query = []
    for system, variant, path in ranking_files(cfg.rankings_dir, split):
        scores = score_rankings(pd.read_parquet(path), labels, ks)
        scores["system"] = system
        scores["model"] = _SEED.sub("", system)
        scores["variant"] = variant
        per_query.append(scores)
    if not per_query:
        raise FileNotFoundError(f"no rankings for split {split!r} in {cfg.rankings_dir}")
    per_query = pd.concat(per_query, ignore_index=True).merge(groups, on="query_id")
    metric_cols = [c for c in per_query.columns if "@" in c]

    def table(frame: pd.DataFrame) -> pd.DataFrame:
        runs = frame.groupby(["model", "variant", "system"])[metric_cols].mean()
        agg = runs.groupby(["model", "variant"]).agg(["mean", "std"])
        agg.columns = [f"{m}_{s}" for m, s in agg.columns]
        agg["runs"] = runs.groupby(["model", "variant"]).size()
        return agg.reset_index()

    tables = {
        "all": table(per_query),
        "with_comments": table(per_query[per_query["has_comments"]]),
        "original_seen": table(per_query[per_query["original_seen"]]),
        "original_unseen": table(per_query[~per_query["original_seen"]]),
    }
    if per_query["asked_after_cutoff"].any():
        tables["asked_after_cutoff"] = table(per_query[per_query["asked_after_cutoff"]])

    comparisons = []
    for model in sorted(per_query["model"].unique()):
        of_model = per_query[per_query["model"] == model]
        for other in ("cm", "cm_info", "cm_nolink", "cmq", "cmd", "cm_snap", "cmd_snap"):
            # Paired within a seed: only the runs that have both variants are averaged, so an
            # ablation trained with one seed is compared with C of that same seed.
            runs = set(of_model.loc[of_model["variant"] == "c", "system"]) & set(
                of_model.loc[of_model["variant"] == other, "system"]
            )
            if not runs:
                continue
            both = of_model[of_model["system"].isin(runs)]
            seed_mean = both.groupby(["variant", "query_id"])[metric_cols].mean()
            a = seed_mean.loc["c"]
            b = seed_mean.loc[other].reindex(a.index)
            g = groups.set_index("query_id").loc[a.index]
            subsets = (
                ("all", slice(None)),
                ("with_comments", g["has_comments"].to_numpy()),
                ("asked_after_cutoff", g["asked_after_cutoff"].to_numpy()),
            )
            for subset, mask in subsets:
                if not isinstance(mask, slice) and not mask.any():
                    continue  # e.g. no val query is asked after the test start
                for metric in COMPARED:
                    res = paired_bootstrap(
                        a[metric].to_numpy()[mask],
                        b[metric].to_numpy()[mask],
                        cfg.eval["bootstrap_samples"],
                        cfg.eval["bootstrap_seed"],
                    )
                    comparisons.append(
                        {
                            "model": model,
                            "baseline": "c",
                            "variant": other,
                            "queries": subset,
                            "metric": metric,
                            "runs": len(runs),
                            **res,
                        }
                    )

    reports = cfg.reports_dir
    reports.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(reports / f"metrics_{split}_{name}.csv", index=False)
    pd.DataFrame(comparisons).to_csv(reports / f"compare_{split}.csv", index=False)
    summary = {
        "split": split,
        "queries": int(len(labels)),
        "queries_with_comments": int(groups["has_comments"].sum()),
        "queries_original_seen": int(groups["original_seen"].sum()),
        "systems": sorted(per_query["system"].unique().tolist()),
    }
    (reports / f"summary_{split}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (reports / f"metrics_{split}.md").write_text(
        markdown(tables["all"], comparisons, summary), encoding="utf-8"
    )
    return summary


def markdown(table: pd.DataFrame, comparisons: list[dict], summary: dict) -> str:
    lines = [
        f"# Kết quả trên tập {summary['split']} ({summary['queries']} query)",
        "",
        "| Model | Cấu hình | Lần chạy | MRR@10 | Recall@1 | Recall@10 | Recall@100 | nDCG@10 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in table.iterrows():

        def cell(m: str, row=r) -> str:
            sd = row.get(f"{m}_std")
            return f"{row[f'{m}_mean']:.4f}" + (f" ± {sd:.4f}" if pd.notna(sd) else "")

        lines.append(
            f"| {r['model']} | {r['variant']} | {r['runs']} | {cell('mrr@10')} | "
            f"{cell('recall@1')} | {cell('recall@10')} | {cell('recall@100')} | "
            f"{cell('ndcg@10')} |"
        )
    lines += [
        "",
        "## So với C (bootstrap ghép cặp, khoảng tin cậy 95%)",
        "",
        "| Model | Cấu hình | Lần chạy | Query | Chỉ số | Chênh lệch | KTC 95% | p |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in comparisons:
        lines.append(
            f"| {c['model']} | {c['variant']} | {c['runs']} | {c['queries']} ({c['n_queries']}) | "
            f"{c['metric']} | {c['mean_diff']:+.4f} | "
            f"[{c['ci95_low']:+.4f}, {c['ci95_high']:+.4f}] | {c['p_value']:.4f} |"
        )
    return "\n".join(lines) + "\n"
