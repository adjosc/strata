"""Factory for constructing a fully wired STRATA orchestrator."""

from __future__ import annotations

from strata.config import StrataConfig, load_config
from strata.paths import STRATA_CONFIG_PATH
from strata.memory.hierarchy import MemoryStack
from strata.memory.l0_working import WorkingMemory
from strata.memory.l1_conversation import ConversationBuffer
from strata.memory.l2_backend import InMemorySemanticBackend, QdrantSemanticBackend, SemanticBackend
from strata.memory.l3_episodic import EpisodicMemory
from strata.monitoring.cost_slo.budgets import BudgetTracker
from strata.monitoring.cost_slo.slo import SLOTracker
from strata.monitoring.trace_store import TraceStore
from strata.orchestrator import Orchestrator
from strata.reflection import ReflectionEngine, RouterFeedbackStore
from strata.resilience.coordinator import ResilienceCoordinator
from strata.safety.engine import SafetyEngine
from strata.safety.policy import SafetyPolicy
from strata.tiers.llm_planner_base import AnthropicMessagesClient
from strata.tiers.tier_0_ingress import Ingress
from strata.tiers.tier_a_playbook import PlaybookExecutor
from strata.tiers.tier_b_small import TierBPlanner
from strata.tiers.tier_c_full import TierCPlanner
from strata.tiers.tier_d_reasoning import TierDPlanner
from strata.tiers.triage_factory import build_triage_router
from strata.tools.examples import EchoTool, MockEmailTool
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import ToolRegistry


def build_l2_backend(config: StrataConfig) -> SemanticBackend:
    if config.l2_backend == "qdrant":
        return QdrantSemanticBackend(url=config.qdrant_url)
    return InMemorySemanticBackend()


def build_orchestrator(
    *,
    config: StrataConfig | None = None,
    config_path: str | None = None,
    client: AnthropicMessagesClient | None = None,
    reflection: ReflectionEngine | None = None,
    resilience: ResilienceCoordinator | None = None,
) -> Orchestrator:
    """Construct orchestrator from configuration."""
    cfg = config or load_config(config_path or STRATA_CONFIG_PATH)
    registry = ToolRegistry()
    registry.register(EchoTool())
    registry.register(MockEmailTool())
    gate = PermissionGate()
    policy = SafetyPolicy.from_yaml(cfg.safety_policy_path)
    policy.fail_closed = cfg.fail_closed
    safety = SafetyEngine(policy)

    memory = MemoryStack(
        l0=WorkingMemory(token_budget=cfg.memory_l0_tokens),
        l1=ConversationBuffer(max_turns=cfg.memory_l1_turns),
        l2=build_l2_backend(cfg),
        l3=EpisodicMemory(),
        l2_threshold=cfg.memory_l2_threshold,
        l2_top_k=cfg.memory_l2_top_k,
    )

    tier_b = TierBPlanner(
        cfg.tier_b_model,
        registry,
        gate,
        safety,
        client=client,
        max_steps=cfg.tier_b_max_steps,
    )
    tier_c = TierCPlanner(
        cfg.tier_c_model,
        registry,
        gate,
        safety,
        client=client,
        max_steps=cfg.tier_c_max_steps,
    )
    tier_d = TierDPlanner(
        cfg.tier_d_model,
        registry,
        gate,
        safety,
        client=client,
        max_steps=cfg.tier_d_max_steps,
        thinking_budget_tokens=cfg.tier_d_thinking_tokens,
    )

    playbooks = PlaybookExecutor(registry)
    playbooks.load_playbooks_from_dir(cfg.playbooks_dir)

    reflection_engine = reflection or ReflectionEngine(
        router_feedback_store=RouterFeedbackStore(cfg.router_feedback_path),
    )

    budget_tracker = None
    if cfg.monitoring_budgets_enabled:
        budget_tracker = BudgetTracker(
            defaults={
                "daily_per_user": cfg.budget_daily_per_user,
                "monthly_per_tenant": cfg.budget_monthly_per_tenant,
            },
            soft_limit_pct=cfg.budget_soft_limit_pct,
            hard_limit_pct=cfg.budget_hard_limit_pct,
        )
    trace_store = TraceStore(cfg.trace_store_path) if cfg.monitoring_trace_store_enabled else None
    slo_tracker = SLOTracker() if cfg.monitoring_slo_enabled else None

    return Orchestrator(
        ingress=Ingress(),
        triage=build_triage_router(cfg),
        memory=memory,
        tier_a=playbooks,
        tier_b=tier_b,
        tier_c=tier_c,
        tier_d=tier_d,
        safety_engine=safety,
        reflection=reflection_engine,
        budget_tracker=budget_tracker,
        trace_store=trace_store,
        slo_tracker=slo_tracker,
        resilience=resilience,
    )
