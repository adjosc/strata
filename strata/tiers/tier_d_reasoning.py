"""Tier D — extended-thinking reasoning agent."""

from __future__ import annotations

from typing import Any

from strata.contracts import Tier
from strata.memory.hierarchy import MemoryContext
from strata.safety.engine import SafetyEngine
from strata.tiers.llm_planner_base import (
    AnthropicMessagesClient,
    ExtendedThinkingConfig,
    LLMPlannerBase,
)
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import ToolRegistry


class TierDPlanner(LLMPlannerBase):
    """Reasoning tier (Opus-class) with extended thinking enabled."""

    def __init__(
        self,
        model: str = "claude-opus-4-7",
        tool_registry: ToolRegistry | None = None,
        permission_gate: PermissionGate | None = None,
        safety_engine: SafetyEngine | None = None,
        *,
        client: AnthropicMessagesClient | None = None,
        max_steps: int = 50,
        thinking_budget_tokens: int = 32000,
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
            latency_budget_ms=None,
            extended_thinking=ExtendedThinkingConfig(
                enabled=True,
                budget_tokens=thinking_budget_tokens,
            ),
        )

    @property
    def tier(self) -> Tier:
        return Tier.REASONING

    def build_system_prompt(self, memory_context: MemoryContext, tools: list[dict[str, Any]]) -> str:
        tool_lines = "\n".join(f"- {t['name']}: {t['description']}" for t in tools)
        memory_block = memory_context.as_prompt_block() or "(no additional memory)"
        return (
            "You are a STRATA Tier D reasoning agent. Think rigorously before acting.\n"
            "Deliberate on tradeoffs, risks, and evidence before proposing tool use.\n"
            f"Available tools:\n{tool_lines or '- none'}\n\n"
            f"Memory context:\n{memory_block}\n\n"
            "End every final answer with <confidence>0.00-1.00</confidence>.\n"
            "Only escalate if human judgment is strictly required."
        )

    @property
    def extended_thinking_enabled(self) -> bool:
        return self._extended_thinking.enabled
