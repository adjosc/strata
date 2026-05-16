"""Tier C — frontier LLM planner with tool use."""

from __future__ import annotations

from typing import Any

from strata.contracts import Tier
from strata.memory.hierarchy import MemoryContext
from strata.safety.engine import SafetyEngine
from strata.tiers.llm_planner_base import AnthropicMessagesClient, LLMPlannerBase
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import ToolRegistry


class TierCPlanner(LLMPlannerBase):
    """Frontier LLM planner (Sonnet-class)."""

    def __init__(
        self,
        model: str,
        tool_registry: ToolRegistry,
        permission_gate: PermissionGate,
        safety_engine: SafetyEngine,
        *,
        client: AnthropicMessagesClient | None = None,
        max_steps: int = 20,
    ) -> None:
        super().__init__(
            model,
            tool_registry,
            permission_gate,
            safety_engine,
            client=client,
            max_steps=max_steps,
        )

    @property
    def tier(self) -> Tier:
        return Tier.FULL_LLM

    def build_system_prompt(self, memory_context: MemoryContext, tools: list[dict[str, Any]]) -> str:
        tool_lines = "\n".join(f"- {t['name']}: {t['description']}" for t in tools)
        memory_block = memory_context.as_prompt_block() or "(no additional memory)"
        return (
            "You are a STRATA Tier C planner. Use tools when helpful.\n"
            f"Available tools:\n{tool_lines or '- none'}\n\n"
            f"Memory context:\n{memory_block}\n\n"
            "End every final answer with <confidence>0.00-1.00</confidence>.\n"
            "If you need a more capable tier, emit <escalate>reason</escalate>."
        )
