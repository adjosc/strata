"""Configuration loading and validation for STRATA deployments."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class TierModelConfig(BaseModel):
    model: str
    max_steps: int = 20


class StrataConfig(BaseModel):
    """Top-level configuration schema."""

    safety_policy_path: str = "policies/default.yaml"
    playbooks_dir: str = "playbooks"
    fail_closed: bool = True

    tier_b_model: str = "claude-haiku-4-5"
    tier_b_max_steps: int = 5
    tier_c_model: str = "claude-sonnet-4-6"
    tier_c_max_steps: int = 20
    tier_d_model: str = "claude-opus-4-7"
    tier_d_max_steps: int = 50
    tier_d_thinking_tokens: int = 32000

    memory_l2_threshold: float = 0.78
    memory_l2_top_k: int = 5
    memory_l1_turns: int = 20
    memory_l0_tokens: int = 8000

    l2_backend: str = "memory"
    qdrant_url: str | None = None

    metrics_host: str = "127.0.0.1"
    metrics_port: int = 9090

    router_feedback_path: str = "data/router_feedback.jsonl"
    extra: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_yaml_dict(cls, raw: dict[str, Any]) -> StrataConfig:
        flat: dict[str, Any] = {}
        safety = raw.get("safety", {})
        if isinstance(safety, dict):
            flat["safety_policy_path"] = safety.get("policy_file", flat.get("safety_policy_path"))
            flat["fail_closed"] = safety.get("fail_closed", True)
        memory = raw.get("memory", {})
        if isinstance(memory, dict):
            flat["memory_l0_tokens"] = memory.get("l0_tokens", 8000)
            flat["memory_l1_turns"] = memory.get("l1_turns", 20)
            flat["memory_l2_top_k"] = memory.get("l2_top_k", 5)
            flat["memory_l2_threshold"] = memory.get("l2_threshold", 0.78)
            flat["l2_backend"] = memory.get("l2_backend", "memory")
            flat["qdrant_url"] = memory.get("qdrant_url")
        tiers = raw.get("tiers", {})
        if isinstance(tiers, dict):
            playbook = tiers.get("playbook", {})
            if isinstance(playbook, dict):
                flat["playbooks_dir"] = playbook.get("directory", "playbooks")
            small = tiers.get("small_llm", {})
            if isinstance(small, dict):
                flat["tier_b_model"] = small.get("model", "claude-haiku-4-5")
                flat["tier_b_max_steps"] = small.get("max_steps", 5)
            full = tiers.get("full_llm", {})
            if isinstance(full, dict):
                flat["tier_c_model"] = full.get("model", "claude-sonnet-4-6")
                flat["tier_c_max_steps"] = full.get("max_steps", 20)
            reasoning = tiers.get("reasoning", {})
            if isinstance(reasoning, dict):
                flat["tier_d_model"] = reasoning.get("model", "claude-opus-4-7")
                flat["tier_d_max_steps"] = reasoning.get("max_steps", 50)
                flat["tier_d_thinking_tokens"] = reasoning.get("max_thinking_tokens", 32000)
        observability = raw.get("observability", {})
        if isinstance(observability, dict):
            flat["metrics_host"] = observability.get("metrics_host", "127.0.0.1")
            flat["metrics_port"] = observability.get("metrics_port", 9090)
        return cls.model_validate(flat)


def load_config(path: str | Path) -> StrataConfig:
    """Load and validate configuration from a YAML file."""
    config_path = Path(path)
    raw: dict[str, Any] = {}
    if config_path.exists():
        with config_path.open(encoding="utf-8") as handle:
            loaded = yaml.safe_load(handle)
            if isinstance(loaded, dict):
                raw = loaded
    return StrataConfig.from_yaml_dict(raw)
