"""Factory for constructing a fully wired STRATA orchestrator."""

from __future__ import annotations

from strata.config import StrataConfig, load_config
from strata.memory.hierarchy import MemoryStack
from strata.memory.l0_working import WorkingMemory
from strata.memory.l1_conversation import ConversationBuffer
from strata.memory.l2_backend import InMemorySemanticBackend, QdrantSemanticBackend, SemanticBackend
from strata.memory.l3_episodic import EpisodicMemory
from strata.orchestrator import Orchestrator
from strata.reflection import ReflectionEngine, RouterFeedbackStore
from strata.safety.engine import SafetyEngine
from strata.safety.policy import SafetyPolicy
from strata.tiers.llm_planner_base import AnthropicMessagesClient
from strata.tiers.tier_0_ingress import Ingress
from strata.tiers.tier_1_triage import TriageRouter
from strata.tiers.tier_a_playbook import PlaybookExecutor
from strata.tiers.tier_b_small import TierBPlanner
from strata.tiers.tier_c_full import TierCPlanner
from strata.tiers.tier_d_reasoning import TierDPlanner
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
    config_path: str = "strata.yaml",
    client: AnthropicMessagesClient | None = None,
    reflection: ReflectionEngine | None = None,
) -> Orchestrator:
    """Construct orchestrator from configuration."""
    cfg = config or load_config(config_path)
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

    return Orchestrator(
        ingress=Ingress(),
        triage=TriageRouter(),
        memory=memory,
        tier_a=playbooks,
        tier_b=tier_b,
        tier_c=tier_c,
        tier_d=tier_d,
        safety_engine=safety,
        reflection=reflection_engine,
    )
