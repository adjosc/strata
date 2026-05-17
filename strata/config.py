"""Configuration loading and validation for STRATA deployments."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from strata.paths import DEFAULT_PLAYBOOKS_DIR, DEFAULT_POLICY_PATH


class TierModelConfig(BaseModel):
    model: str
    max_steps: int = 20


class StrataConfig(BaseModel):
    """Top-level configuration schema."""

    safety_policy_path: str = DEFAULT_POLICY_PATH
    playbooks_dir: str = DEFAULT_PLAYBOOKS_DIR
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

    triage_classifier_backend: str = "heuristic"
    triage_model_dir: str = "models/triage"
    triage_embed_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    training_model_root: str = "models"
    training_default_text_encoder: str = "sentence-transformers/all-MiniLM-L6-v2"
    training_file_max_bytes: int = 5_000_000

    distillation_enabled: bool = False
    distillation_trace_dir: str = "data/traces"
    distillation_min_corpus_size: int = 1000
    distillation_quality_threshold: float = 0.85
    distillation_canary_fraction: float = 0.05
    distillation_auto_rollback: bool = True

    active_learning_enabled: bool = False
    active_uncertainty_weight: float = 0.6
    active_diversity_weight: float = 0.3
    active_coverage_weight: float = 0.1
    active_queue_limit: int = 500
    active_synthetic_enabled: bool = True
    active_synthetic_max_per_intent: int = 200
    active_synthetic_model: str = "claude-sonnet-4-6"

    monitoring_drift_enabled: bool = True
    monitoring_drift_psi_threshold: float = 0.2
    monitoring_drift_baseline_window: str = "7d"

    monitoring_quality_enabled: bool = True
    monitoring_quality_accuracy_drop_pp: float = 0.02
    monitoring_quality_feedback_drop_pp: float = 0.05

    monitoring_shadow_enabled: bool = False
    monitoring_shadow_fraction: float = 0.10

    monitoring_budgets_enabled: bool = True
    monitoring_slo_enabled: bool = True
    monitoring_trace_store_enabled: bool = True
    trace_store_path: str = "data/traces/requests.jsonl"
    budget_daily_per_user: float = 1.0
    budget_monthly_per_tenant: float = 1000.0
    budget_soft_limit_pct: float = 0.80
    budget_hard_limit_pct: float = 1.00

    streaming_drop_fine_events: bool = True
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
                flat["playbooks_dir"] = playbook.get("directory", DEFAULT_PLAYBOOKS_DIR)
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
        triage = raw.get("triage", {})
        if isinstance(triage, dict):
            flat["triage_classifier_backend"] = triage.get("classifier_backend", "heuristic")
            flat["triage_model_dir"] = triage.get("model_dir", "models/triage")
            flat["triage_embed_model"] = triage.get("embed_model", flat.get("triage_embed_model"))
        training = raw.get("training", {})
        if isinstance(training, dict):
            flat["training_model_root"] = training.get("model_root", "models")
            flat["training_default_text_encoder"] = training.get(
                "default_text_encoder",
                flat.get("triage_embed_model", "sentence-transformers/all-MiniLM-L6-v2"),
            )
            file_bundle = training.get("file_bundle", {})
            if isinstance(file_bundle, dict):
                flat["training_file_max_bytes"] = file_bundle.get("max_file_bytes", 5_000_000)
        distillation = raw.get("distillation", {})
        if isinstance(distillation, dict):
            flat["distillation_enabled"] = distillation.get("enabled", False)
            flat["distillation_trace_dir"] = distillation.get("trace_dir", "data/traces")
            flat["distillation_min_corpus_size"] = distillation.get("min_corpus_size", 1000)
            flat["distillation_quality_threshold"] = distillation.get("quality_threshold", 0.85)
            flat["distillation_canary_fraction"] = distillation.get("canary_fraction", 0.05)
            flat["distillation_auto_rollback"] = distillation.get("auto_rollback", True)
        active = raw.get("active_learning", {})
        if isinstance(active, dict):
            flat["active_learning_enabled"] = active.get("enabled", False)
            sampling = active.get("sampling", {})
            if isinstance(sampling, dict):
                flat["active_uncertainty_weight"] = sampling.get("uncertainty_weight", 0.6)
                flat["active_diversity_weight"] = sampling.get("diversity_weight", 0.3)
                flat["active_coverage_weight"] = sampling.get("coverage_weight", 0.1)
            flat["active_queue_limit"] = active.get("queue_size_limit", 500)
            synthetic = active.get("synthetic", {})
            if isinstance(synthetic, dict):
                flat["active_synthetic_enabled"] = synthetic.get("enabled", True)
                flat["active_synthetic_max_per_intent"] = synthetic.get("max_per_intent", 200)
                flat["active_synthetic_model"] = synthetic.get(
                    "generation_model",
                    "claude-sonnet-4-6",
                )
        monitoring = raw.get("monitoring", {})
        if isinstance(monitoring, dict):
            drift = monitoring.get("drift", {})
            if isinstance(drift, dict):
                flat["monitoring_drift_enabled"] = drift.get("enabled", True)
                detectors = drift.get("detectors", {})
                if isinstance(detectors, dict):
                    inp = detectors.get("input", {})
                    if isinstance(inp, dict):
                        flat["monitoring_drift_psi_threshold"] = inp.get("psi_threshold", 0.2)
                        flat["monitoring_drift_baseline_window"] = inp.get("baseline_window", "7d")
            quality = monitoring.get("quality", {})
            if isinstance(quality, dict):
                flat["monitoring_quality_enabled"] = quality.get("enabled", True)
                thresholds = quality.get("thresholds", {})
                if isinstance(thresholds, dict):
                    flat["monitoring_quality_accuracy_drop_pp"] = thresholds.get(
                        "accuracy_drop_pp",
                        0.02,
                    )
                    flat["monitoring_quality_feedback_drop_pp"] = thresholds.get(
                        "feedback_drop_pp",
                        0.05,
                    )
            shadow = monitoring.get("shadow", {})
            if isinstance(shadow, dict):
                flat["monitoring_shadow_enabled"] = shadow.get("enabled", False)
                sampler = shadow.get("sampler", {})
                if isinstance(sampler, dict):
                    flat["monitoring_shadow_fraction"] = sampler.get("fraction", 0.10)
            cost_slo = monitoring.get("cost_slo", {})
            if isinstance(cost_slo, dict):
                budgets = cost_slo.get("budgets", {})
                if isinstance(budgets, dict):
                    flat["monitoring_budgets_enabled"] = budgets.get("enabled", True)
                    defaults = budgets.get("defaults", {})
                    if isinstance(defaults, dict):
                        flat["budget_daily_per_user"] = defaults.get("daily_per_user", 1.0)
                        flat["budget_monthly_per_tenant"] = defaults.get(
                            "monthly_per_tenant",
                            1000.0,
                        )
                    flat["budget_soft_limit_pct"] = budgets.get("soft_limit_pct", 0.80)
                    flat["budget_hard_limit_pct"] = budgets.get("hard_limit_pct", 1.00)
                flat["monitoring_slo_enabled"] = bool(cost_slo.get("slos")) or cost_slo.get(
                    "enabled",
                    True,
                )
        extra_section: dict[str, Any] = dict(flat.get("extra", {}))
        for section in ("resilience", "auth", "jobs", "webhooks", "streaming"):
            if section in raw:
                extra_section[section] = raw[section]
        if extra_section:
            flat["extra"] = extra_section
        streaming = raw.get("streaming", {})
        if isinstance(streaming, dict):
            flat["streaming_drop_fine_events"] = streaming.get(
                "drop_fine_events_on_slow_client",
                True,
            )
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
