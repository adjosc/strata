"""Tier B — small LLM planner with restricted tools."""

from __future__ import annotations

from typing import Any

from strata.contracts import Tier
from strata.memory.hierarchy import MemoryContext
from strata.safety.engine import SafetyEngine
from strata.tiers.llm_planner_base import AnthropicMessagesClient, LLMPlannerBase
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import RiskClass, Tool, ToolRegistry


class TierBPlanner(LLMPlannerBase):
    """Small LLM planner (Haiku-class) with LOW-risk tools only."""

    def __init__(
        self,
        model: str = "claude-haiku-4-5",
        tool_registry: ToolRegistry | None = None,
        permission_gate: PermissionGate | None = None,
        safety_engine: SafetyEngine | None = None,
        *,
        client: AnthropicMessagesClient | None = None,
        max_steps: int = 5,
        latency_budget_ms: float = 10_000.0,
    ) -> None:
        if tool_registry is None or permission_gate is None or safety_engine is None:
            msg = "tool_registry, permission_gate, and safety_engine are required"
            raise ValueError(msg)
        super().__init__(
            model,
            tool_registry,
            permission_gate,
            safety_engine,
            client=client,
            max_steps=max_steps,
            latency_budget_ms=latency_budget_ms,
        )

    @property
    def tier(self) -> Tier:
        return Tier.SMALL_LLM

    def filter_tools(self, tools: list[Tool]) -> list[Tool]:
        return [
            tool
            for tool in tools
            if tool.meta.risk_class == RiskClass.LOW
            and self.tier in tool.meta.permitted_tiers
        ]

    def build_system_prompt(self, memory_context: MemoryContext, tools: list[dict[str, Any]]) -> str:
        tool_lines = "\n".join(f"- {t['name']}: {t['description']}" for t in tools)
        memory_block = memory_context.as_prompt_block() or "(no additional memory)"
        return (
            "You are a STRATA Tier B (small) planner. Keep answers concise.\n"
            "Only LOW-risk tools are available.\n"
            f"Available tools:\n{tool_lines or '- none'}\n\n"
            f"Memory context:\n{memory_block}\n\n"
            "End every final answer with <confidence>0.00-1.00</confidence>.\n"
            "Emit <escalate>reason</escalate> if the task needs more capability."
        )
