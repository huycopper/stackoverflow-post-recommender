from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ModelConfig:
    clean_dir: Path
    out_dir: Path
    reports_dir: Path
    split: dict[str, Any]
    text: dict[str, Any]
    encoder: dict[str, Any]
    train: dict[str, Any]
    eval: dict[str, Any]
    experiments: dict[str, Any] = field(default_factory=dict)

    @property
    def rankings_dir(self) -> Path:
        return self.out_dir / "rankings"

    @property
    def models_dir(self) -> Path:
        return self.out_dir / "models"


def load_config(path: str | Path) -> ModelConfig:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    paths = {key: Path(value) for key, value in data["paths"].items()}
    return ModelConfig(
        **paths,
        split=data["split"],
        text=data["text"],
        encoder=data["encoder"],
        train=data["train"],
        eval=data["eval"],
        experiments=data.get("experiments", {}),
    )


def with_experiment(cfg: ModelConfig, name: str) -> ModelConfig:
    """The config with [experiments.<name>] overriding its encoder and train tables."""
    if name not in cfg.experiments:
        raise KeyError(f"no [experiments.{name}] in the config")
    overrides = cfg.experiments[name]
    unknown = set(overrides) - {"encoder", "train"}
    if unknown:
        raise ValueError(f"experiment {name} overrides unknown tables: {sorted(unknown)}")
    return replace(cfg, **{t: {**getattr(cfg, t), **values} for t, values in overrides.items()})
