"""Example tools for testing and development."""

from __future__ import annotations

from typing import Any

from strata.contracts import CostRecord, Tier
from strata.tools.registry import (
    RateLimit,
    RiskClass,
    SideEffectClass,
    Tool,
    ToolMeta,
    ToolResult,
)


class EchoTool(Tool):
    """Echoes input text — safe, idempotent, no side effects."""

    meta = ToolMeta(
        name="echo",
        description="Return the input message unchanged",
        cost_estimate=CostRecord(latency_ms=0.1),
        side_effects=SideEffectClass.NONE,
        risk_class=RiskClass.LOW,
        idempotent=True,
        permitted_tiers={
            Tier.PLAYBOOK,
            Tier.SMALL_LLM,
            Tier.FULL_LLM,
            Tier.REASONING,
        },
        input_schema={
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
            "additionalProperties": False,
        },
    )

    async def execute(self, **kwargs: Any) -> ToolResult:
        message = str(kwargs.get("message", ""))
        return ToolResult(success=True, output=message, cost=self.meta.cost_estimate)


class MockEmailTool(Tool):
    """Simulated outbound email — external, irreversible, approval required."""

    meta = ToolMeta(
        name="send_email",
        description="Send an email (mock)",
        cost_estimate=CostRecord(latency_ms=50.0, dollars=0.001),
        side_effects=SideEffectClass.EXTERNAL,
        risk_class=RiskClass.IRREVERSIBLE,
        idempotent=False,
        requires_approval=True,
        permitted_tiers={Tier.FULL_LLM, Tier.REASONING},
        rate_limit=RateLimit(window_seconds=3600, max_calls=5),
        input_schema={
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to", "subject", "body"],
            "additionalProperties": False,
        },
    )

    async def execute(self, **kwargs: Any) -> ToolResult:
        return ToolResult(
            success=True,
            output={"sent": True, "to": kwargs.get("to")},
            cost=self.meta.cost_estimate,
        )
