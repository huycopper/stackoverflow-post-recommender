"""Training loss and validation MRR@10 against the training step, from the saved train logs.

    uv run --group model --group eda python scripts/model_learning_curves.py

Reads data/model/models/e5_ft__<c|cm>__s<seed>/train_log.json; a run without a log is skipped.
"""

from __future__ import annotations

import argparse
import json

import matplotlib.pyplot as plt
import pandas as pd

from so_recommender.eda.style import INK_2, SERIES, apply, footnote, save
from so_recommender.models.contrastive.config import load_config

VAL = "eval_val_cosine_mrr@10"
NAMES = {"c": "C (content)", "cm": "C+Cm (with comments)"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="config/model.toml")
    cfg = load_config(parser.parse_args().config)

    rows = []
    for variant in NAMES:
        for seed in cfg.train["seeds"]:
            path = cfg.models_dir / f"e5_ft__{variant}__s{seed}" / "train_log.json"
            if not path.exists():
                continue
            for entry in json.loads(path.read_text(encoding="utf-8"))["log_history"]:
                for key, metric in (("loss", "loss"), (VAL, "val")):
                    if key in entry:
                        rows.append((variant, seed, metric, entry["step"], entry[key]))
    data = pd.DataFrame(rows, columns=["variant", "seed", "metric", "step", "value"])
    runs = data.groupby("variant")["seed"].nunique()

    apply()
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for ax, metric, title in (
        (axes[0], "loss", "Training loss"),
        (axes[1], "val", "Validation MRR@10"),
    ):
        for color, variant in zip(SERIES, runs.index, strict=False):
            part = data[(data["variant"] == variant) & (data["metric"] == metric)]
            for _, run in part.groupby("seed"):
                ax.plot(run["step"], run["value"], color=color, lw=0.8, alpha=0.35)
            mean = part.groupby("step")["value"].mean()
            ax.plot(mean.index, mean, color=color, lw=2, label=NAMES[variant])
        ax.set_title(title)
        ax.set_xlabel("training step (batch of 64)")
        ax.axvline(data["step"].max() / 2, color=INK_2, lw=0.8, ls=":")
    axes[1].legend(loc="lower right")
    counts = ", ".join(f"{NAMES[v]}: {n} runs" for v, n in runs.items())
    footnote(fig, f"Thick: mean over seeds; thin: single runs. {counts}. Dotted: end of epoch 1.")
    print(save(fig, cfg.reports_dir / "learning_curves.png"))

    val = data[data["metric"] == "val"].groupby(["variant", "step"])["value"].agg(["mean", "std"])
    val.round(4).to_csv(cfg.reports_dir / "learning_curves.csv")
    print(val.round(4))


if __name__ == "__main__":
    main()
