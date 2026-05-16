"""Config loading edge cases (Prompt 37)."""

from __future__ import annotations

from pathlib import Path

import yaml

from strata.config import StrataConfig, load_config
from strata.paths import DEFAULT_POLICY_PATH, STRATA_CONFIG_PATH


def test_load_repo_config() -> None:
    cfg = load_config(STRATA_CONFIG_PATH)
    assert isinstance(cfg, StrataConfig)
    assert cfg.safety_policy_path


def test_load_config_from_yaml(tmp_path: Path) -> None:
    path = tmp_path / "strata.yaml"
    path.write_text(
        yaml.dump(
            {
                "safety": {"policy_file": DEFAULT_POLICY_PATH, "fail_closed": True},
                "tiers": {"small_llm": {"model": "custom-model", "max_steps": 3}},
                "triage": {
                    "classifier_backend": "heuristic",
                    "embed_model": "sentence-transformers/all-MiniLM-L6-v2",
                },
            },
        ),
        encoding="utf-8",
    )
    cfg = load_config(path)
    assert cfg.tier_b_model == "custom-model"
    assert cfg.tier_b_max_steps == 3
