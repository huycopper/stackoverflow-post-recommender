from __future__ import annotations

import tomllib
from dataclasses import dataclass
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
    )
