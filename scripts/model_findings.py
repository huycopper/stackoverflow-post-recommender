"""Extra numbers for reports/model/findings.md that the standard report does not give.

    uv run --group model python scripts/model_findings.py

Needs the test rankings and, for the one-model 2x2, the cached C and C+Cm embeddings of every
seed (`dense --variants cmq cmd` or `cm_snap cmd_snap`). Writes reports/model/findings_numbers.json.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from so_recommender.models.contrastive.config import load_config
from so_recommender.models.contrastive.metrics import paired_bootstrap, score_rankings
from so_recommender.models.contrastive.report import subgroups
from so_recommender.models.contrastive.retrieval import dense_rank
from so_recommender.models.contrastive.text import creation_dates

cfg = load_config("config/model.toml")
D = cfg.out_dir
labels = pd.read_parquet(D / "labels.parquet")
cutoff = labels.loc[labels.split == "test", "closed_date"].min()
test = labels[labels.split == "test"].reset_index(drop=True)
texts = pd.read_parquet(D / "texts.parquet", columns=["question_id", "n_comments"])
groups = subgroups(
    test,
    texts,
    pd.read_parquet(D / "pairs_train.parquet"),
    creation_dates(cfg.clean_dir),
    cutoff,
).set_index("query_id")
METRICS = ["mrr@10", "recall@10", "recall@100"]
SEEDS = [13, 42, 87]


def per_query(ranking: pd.DataFrame) -> pd.DataFrame:
    return score_rankings(ranking, test, cfg.eval["ks"]).set_index("query_id").loc[groups.index]


def ranked(system: str, variant: str) -> pd.DataFrame:
    return per_query(pd.read_parquet(cfg.rankings_dir / f"{system}__{variant}__test.parquet"))


def mean_over(seeds: list[int], variant: str) -> pd.DataFrame:
    return sum(ranked(f"e5_ft_s{s}", variant)[METRICS] for s in seeds) / len(seeds)


def compare(a: pd.DataFrame, b: pd.DataFrame, mask=None) -> dict:
    """b minus a, paired bootstrap."""
    mask = np.ones(len(a), bool) if mask is None else mask
    out = {}
    for m in METRICS:
        r = paired_bootstrap(
            a[m].to_numpy()[mask],
            b[m].to_numpy()[mask],
            cfg.eval["bootstrap_samples"],
            cfg.eval["bootstrap_seed"],
        )
        out[m] = {"a": float(a[m][mask].mean()), "b": float(b[m][mask].mean()), **r}
    return out


clean = groups.asked_after_cutoff.to_numpy()
subsets = {"all": None, "asked_after_cutoff": clean}
out: dict = {"counts": {k: int(groups[k].sum()) for k in groups.columns}}

out["per_seed"] = {
    f"s{s}": {v: ranked(f"e5_ft_s{s}", v)[METRICS].mean().to_dict() for v in ["c", "cm"]}
    for s in SEEDS
}

# Same seeds on both sides of every snapshot comparison.
for name, mask in subsets.items():
    c, cm, snap = (mean_over(SEEDS, v) for v in ["c", "cm", "cm_snap"])
    out[f"snapshot_{name}"] = {
        "cm_vs_c": compare(c, cm, mask),
        "cm_snap_vs_c": compare(c, snap, mask),
        "cm_snap_vs_cm": compare(cm, snap, mask),
    }

# Ablations: seed 13 only, against C+Cm of the same seed.
base = ranked("e5_ft_s13", "cm")[METRICS]
out["ablation_vs_cm"] = {
    v: compare(base, ranked("e5_ft_s13", v)[METRICS]) for v in ["cm_info", "cm_nolink"]
}

# One model (trained on C+Cm), comments switched on and off at inference time, per side.
ids = pd.read_parquet(D / "texts.parquet", columns=["question_id"]).question_id.tolist()
query_ids = test.duplicate_id.astype(int).tolist()
cells: dict[str, list[pd.DataFrame]] = {}
for seed in SEEDS:
    emb = {
        t: np.load(D / "embeddings" / f"e5_ft_s{seed}__model-cm__text-{t}.npy") for t in ["c", "cm"]
    }
    ranking = dense_rank(ids, emb["c"], query_ids, cfg.eval["depth"], query_emb=emb["c"])
    cells.setdefault("cmmodel_c_c", []).append(per_query(ranking)[METRICS])
    for key, variant in [("cmmodel_cm_c", "cmq"), ("cmmodel_c_cm", "cmd"), ("cmmodel_cm_cm", "cm")]:
        cells.setdefault(key, []).append(ranked(f"e5_ft_s{seed}", variant)[METRICS])
mean = {k: sum(v) / len(v) for k, v in cells.items()}
c_model = mean_over(SEEDS, "c")
mean["cmodel_c_c"] = c_model
for name, mask in subsets.items():
    m = np.ones(len(test), bool) if mask is None else mask
    out[f"one_model_{name}"] = {k: v[m].mean().to_dict() for k, v in mean.items()}
    out[f"one_model_tests_{name}"] = {
        "training_with_comments_no_comments_at_inference": compare(
            c_model, mean["cmmodel_c_c"], mask
        ),
        "add_doc_comments": compare(mean["cmmodel_c_c"], mean["cmmodel_c_cm"], mask),
        "add_query_comments": compare(mean["cmmodel_c_c"], mean["cmmodel_cm_c"], mask),
        "add_both": compare(mean["cmmodel_c_c"], mean["cmmodel_cm_cm"], mask),
    }

# Originals seen in training against originals never seen: does the gain carry over?
c3, cm3 = mean_over(SEEDS, "c"), mean_over(SEEDS, "cm")
zero_c, zero_cm = ranked("e5_zero", "c")[METRICS], ranked("e5_zero", "cm")[METRICS]
seen = groups.original_seen.to_numpy()
for name, mask in {"original_seen": seen, "original_unseen": ~seen}.items():
    out[f"groups_{name}"] = {
        "n": int(mask.sum()),
        "finetune_vs_zero_on_c": compare(zero_c, c3, mask),
        "finetune_vs_zero_on_cm": compare(zero_cm, cm3, mask),
        "cm_vs_c_finetuned": compare(c3, cm3, mask),
    }

path = cfg.reports_dir / "findings_numbers.json"
path.write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps(out, indent=1))
