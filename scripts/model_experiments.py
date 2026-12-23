"""Run the extra experiments of decision D22: other encoders and loss ablations.

Every step is skipped when its output already exists, and a stopped training run resumes from
its last checkpoint, so the script can be stopped and started again.

    uv run --group model python scripts/model_experiments.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

from model_run_all import ROOT, run

from so_recommender.models.contrastive.config import load_config

SEED = 13
# Experiments repeated with every seed of the main runs; the others use SEED only.
MORE_SEEDS = {"e5_ft_tau50": [42, 87]}
# (experiment, input configurations); *_zero are ranked as downloaded, the others are trained.
PLAN = [
    ("bge_zero", ["c", "cm"]),
    ("e5_ft_nohn", ["c"]),
    ("bge_ft", ["c", "cm"]),
    ("e5_ft_tau10", ["c"]),
    ("e5_ft_tau50", ["c", "cm"]),
    ("e5base_zero", ["c", "cm"]),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="config/model.toml")
    parser.add_argument("--only", nargs="+", help="names from PLAN; default: all of them")
    args = parser.parse_args()
    cfg = load_config(ROOT / args.config)
    models, rankings = ROOT / cfg.models_dir, ROOT / cfg.rankings_dir

    def ranked(system: str, variant: str) -> bool:
        return (rankings / f"{system}__{variant}__test.parquet").exists()

    for name, variants in PLAN:
        if args.only and name not in args.only:
            continue
        exp = ["--experiment", name]
        for variant in variants:
            if name.endswith("_zero"):
                if not ranked(name, variant):
                    run(args.config, "dense", *exp, "--system", name, "--variants", variant)
                continue
            for seed in [SEED, *MORE_SEEDS.get(name, [])]:
                model: Path = models / f"{name}__{variant}__s{seed}"
                if not (model / "train_log.json").exists():
                    run(args.config, "train", *exp, "--variant", variant, "--seed", str(seed))
                system = f"{name}_s{seed}"
                if not ranked(system, variant):
                    run(
                        args.config,
                        "dense",
                        *exp,
                        "--system",
                        system,
                        "--model",
                        str(models / f"{name}__{{variant}}__s{seed}"),
                        "--variants",
                        variant,
                    )


if __name__ == "__main__":
    main()
