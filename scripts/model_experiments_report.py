"""Score the experiments of decision D22 and compare them with the main runs of the same seed.

    uv run --group model python scripts/model_experiments_report.py

Writes reports/model/experiments.json. Systems without a ranking yet are left out, so it can be
run while scripts/model_experiments.py is still working.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from so_recommender.models.contrastive.config import load_config
from so_recommender.models.contrastive.metrics import paired_bootstrap, score_rankings

SEEDS = (13, 42, 87)
# Systems averaged over SEEDS, per query, to compare C with C+Cm at each scale.
SEED_MEANS = ("e5_ft", "e5_ft_tau50")
METRICS = ("mrr@10", "ndcg@10", "recall@1", "recall@10", "recall@100")
RUNS = [
    ("bm25", "c"),
    ("e5_zero", "c"),
    ("e5_zero", "cm"),
    ("bge_zero", "c"),
    ("bge_zero", "cm"),
    ("e5base_zero", "c"),
    ("e5base_zero", "cm"),
    ("e5_ft_s13", "c"),
    ("e5_ft_s13", "cm"),
    ("e5_ft_nohn_s13", "c"),
    ("e5_ft_tau10_s13", "c"),
    ("e5_ft_tau50_s13", "c"),
    ("e5_ft_tau50_s13", "cm"),
    ("bge_ft_s13", "c"),
    ("bge_ft_s13", "cm"),
]
# (baseline, compared): the interval is for compared - baseline.
PAIRS = [
    (("e5_ft_s13", "c"), ("e5_ft_nohn_s13", "c")),
    (("e5_ft_s13", "c"), ("e5_ft_tau10_s13", "c")),
    (("e5_ft_s13", "c"), ("e5_ft_tau50_s13", "c")),
    (("e5_ft_tau50_s13", "c"), ("e5_ft_tau50_s13", "cm")),
    (("e5_ft_s13", "cm"), ("e5_ft_tau50_s13", "cm")),
    (("e5_zero", "c"), ("e5_ft_tau50_s13", "cm")),
    (("bge_zero", "c"), ("bge_ft_s13", "c")),
    (("bge_ft_s13", "c"), ("bge_ft_s13", "cm")),
    (("e5_ft_s13", "c"), ("e5_ft_s13", "cm")),
    (("e5_ft_s13", "c"), ("bge_ft_s13", "c")),
    (("e5_ft_s13", "cm"), ("bge_ft_s13", "cm")),
    (("e5_zero", "c"), ("bge_zero", "c")),
    (("e5_zero", "c"), ("e5base_zero", "c")),
    (("e5_zero", "c"), ("e5_zero", "cm")),
    (("bge_zero", "c"), ("bge_zero", "cm")),
    (("e5base_zero", "c"), ("e5base_zero", "cm")),
]


def seed_means(cfg, labels: pd.DataFrame, seen_ids: set) -> dict:
    """C against C+Cm with the per-query scores averaged over all seeds.

    The unseen group is also tested on validation and test together: it is small, and neither
    split is used for training. That pooled test was added after the one-seed results were known.
    """
    out: dict = {}
    parts = {s: labels[labels["split"] == s].reset_index(drop=True) for s in ("val", "test")}
    unseen = {
        s: ~p["relevant"].map(lambda rel: any(r in seen_ids for r in rel)).to_numpy()
        for s, p in parts.items()
    }
    for name in SEED_MEANS:
        paths = {
            (split, variant, seed): cfg.rankings_dir / f"{name}_s{seed}__{variant}__{split}.parquet"
            for split in parts
            for variant in ("c", "cm")
            for seed in SEEDS
        }
        if not all(p.exists() for p in paths.values()):
            continue
        block: dict = {}
        for metric in ("mrr@10", "recall@10"):
            per_seed = {
                key: score_rankings(pd.read_parquet(p), parts[key[0]], cfg.eval["ks"])[
                    metric
                ].to_numpy()
                for key, p in paths.items()
            }
            mean = {
                (s, v): np.mean([per_seed[s, v, seed] for seed in SEEDS], axis=0)
                for s in parts
                for v in ("c", "cm")
            }
            groups = {}
            for s in parts:
                for group, mask in (
                    ("all", unseen[s] | True),
                    ("seen", ~unseen[s]),
                    ("unseen", unseen[s]),
                ):
                    groups[f"{s}_{group}"] = (mean[s, "c"][mask], mean[s, "cm"][mask])
            groups["val+test_unseen"] = tuple(
                np.concatenate([groups["val_unseen"][i], groups["test_unseen"][i]]) for i in (0, 1)
            )
            block[metric] = {
                group: {
                    "c": round(float(c.mean()), 4),
                    "cm": round(float(cm.mean()), 4),
                    **{
                        k: round(v, 4)
                        for k, v in paired_bootstrap(
                            c, cm, cfg.eval["bootstrap_samples"], cfg.eval["bootstrap_seed"]
                        ).items()
                    },
                }
                for group, (c, cm) in groups.items()
            }
            block[metric]["per_seed"] = {
                f"{s}|{v}|s{seed}": round(float(x.mean()), 4)
                for (s, v, seed), x in per_seed.items()
            }
        out[name] = block
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="config/model.toml")
    cfg = load_config(parser.parse_args().config)
    labels = pd.read_parquet(cfg.out_dir / "labels.parquet")
    train = pd.read_parquet(cfg.out_dir / "pairs_train.parquet")
    seen_ids = set(train["duplicate_id"]) | set(train["original_id"])
    out: dict = {}
    for split in ("val", "test"):
        part = labels[labels["split"] == split].reset_index(drop=True)
        seen = part["relevant"].map(lambda rel: any(r in seen_ids for r in rel)).to_numpy()
        scores = {}
        for system, variant in RUNS:
            path = cfg.rankings_dir / f"{system}__{variant}__{split}.parquet"
            if path.exists():
                scores[system, variant] = score_rankings(
                    pd.read_parquet(path), part, cfg.eval["ks"]
                )
        table = {
            f"{s}|{v}": {
                **{m: round(float(d[m].mean()), 4) for m in METRICS},
                "mrr@10_seen": round(float(d["mrr@10"][seen].mean()), 4),
                "mrr@10_unseen": round(float(d["mrr@10"][~seen].mean()), 4),
            }
            for (s, v), d in scores.items()
        }
        compared = []
        for base, other in PAIRS:
            if base not in scores or other not in scores:
                continue
            for metric in ("mrr@10", "recall@10"):
                for group, mask in (("all", seen | True), ("seen", seen), ("unseen", ~seen)):
                    res = paired_bootstrap(
                        scores[base][metric].to_numpy()[mask],
                        scores[other][metric].to_numpy()[mask],
                        cfg.eval["bootstrap_samples"],
                        cfg.eval["bootstrap_seed"],
                    )
                    compared.append(
                        {
                            "baseline": "|".join(base),
                            "compared": "|".join(other),
                            "metric": metric,
                            "queries": group,
                            **{k: round(v, 4) for k, v in res.items()},
                        }
                    )
        out[split] = {"systems": table, "comparisons": compared}
    out["seed_means"] = seed_means(cfg, labels, seen_ids)
    path = cfg.reports_dir / "experiments.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    for split in ("val", "test"):
        block = out[split]
        print(split)
        print(pd.DataFrame(block["systems"]).T.to_string())
        shown = pd.DataFrame(block["comparisons"])
        print(shown[(shown["metric"] == "mrr@10")].to_string(index=False))
    for name, block in out["seed_means"].items():
        print(name, "mean over seeds, C against C+Cm")
        rows = {g: v for g, v in block["mrr@10"].items() if g != "per_seed"}
        print(pd.DataFrame(rows).T.to_string())


if __name__ == "__main__":
    main()
