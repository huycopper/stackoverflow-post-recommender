from pathlib import Path

import pytest

from so_recommender.models.contrastive.config import load_config, with_experiment

CONFIG = Path(__file__).resolve().parents[3] / "config" / "model.toml"


def test_experiment_overrides_only_the_listed_keys():
    cfg = load_config(CONFIG)
    exp = with_experiment(cfg, "e5_ft_tau10")
    assert exp.train == {**cfg.train, "scale": 10.0}
    assert exp.encoder == cfg.encoder
    assert cfg.train["scale"] == 20.0  # the base config is left alone


def test_every_experiment_in_the_config_applies():
    cfg = load_config(CONFIG)
    for name in cfg.experiments:
        exp = with_experiment(cfg, name)
        assert (exp.encoder, exp.train) != (cfg.encoder, cfg.train)
        # An override with a typo in its key would silently change nothing in the run.
        assert set(exp.encoder) == set(cfg.encoder)
        assert set(exp.train) <= set(cfg.train) | {"use_hard_negatives"}


def test_unknown_experiment_is_an_error():
    with pytest.raises(KeyError):
        with_experiment(load_config(CONFIG), "nope")
