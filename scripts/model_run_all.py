"""Run the fine-tuning plan locally, the same loop as notebooks/model_colab.ipynb.

Every step is skipped when its output already exists, so the script can be stopped and
started again: a stopped training run resumes from its last checkpoint.

    uv run --group model python scripts/model_run_all.py --seeds 42 87
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from so_recommender.models.contrastive.config import load_config  # noqa: E402


def run(cfg_path: str, *args: str) -> None:
    cmd = [sys.executable, "-m", "so_recommender.models.contrastive", "--config", cfg_path, *args]
    print(">>", " ".join(cmd), flush=True)
    # transformers 5 fetches a GELU kernel from the Hugging Face Hub on every train/eval
    # switch; one dropped request stops the run. The plain torch GELU is used instead.
    env = {**os.environ, "USE_HUB_KERNELS": "0"}
    subprocess.run(cmd, check=True, cwd=ROOT, env=env)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="config/model.toml")
    parser.add_argument("--seeds", type=int, nargs="+", help="default: the seeds in the config")
    parser.add_argument("--ablation-seed", type=int, default=13)
    parser.add_argument("--no-ablations", action="store_true")
    args = parser.parse_args()

    cfg = load_config(ROOT / args.config)
    seeds = args.seeds or list(cfg.train["seeds"])
    models, rankings = ROOT / cfg.models_dir, ROOT / cfg.rankings_dir  # no-op if absolute

    def ranked(system: str, variant: str) -> bool:
        return (rankings / f"{system}__{variant}__test.parquet").exists()

    def model_template(seed: int) -> str:
        return str(models / f"e5_ft__{{variant}}__s{seed}")

    def train_and_rank(variant: str, seed: int, keep: bool = False) -> None:
        if not (models / f"e5_ft__{variant}__s{seed}" / "train_log.json").exists():
            run(args.config, "train", "--variant", variant, "--seed", str(seed))
        if not ranked(f"e5_ft_s{seed}", variant):
            extra = ["--keep-embeddings"] if keep else []
            run(
                args.config,
                "dense",
                "--system",
                f"e5_ft_s{seed}",
                "--model",
                model_template(seed),
                "--variants",
                variant,
                *extra,
            )

    for seed in seeds:
        train_and_rank("c", seed)
        train_and_rank("cm", seed, keep=True)  # cmq/cmd reuse the C+Cm vectors
        if not ranked(f"e5_ft_s{seed}", "cmq"):
            run(
                args.config,
                "dense",
                "--system",
                f"e5_ft_s{seed}",
                "--model",
                model_template(seed),
                "--variants",
                "cmq",
                "cmd",
            )

    if not args.no_ablations:
        for variant in ["cm_info", "cm_nolink"]:
            train_and_rank(variant, args.ablation_seed)


if __name__ == "__main__":
    main()
