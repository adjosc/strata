"""Tests for Tier D reasoning planner."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from strata.contracts import AgentRequest, Tier
from strata.memory.hierarchy import MemoryContext
from strata.safety.engine import SafetyEngine
from strata.safety.policy import SafetyPolicy
from strata.tiers.tier_d_reasoning import TierDPlanner
from strata.tools.examples import EchoTool
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import ToolRegistry


@dataclass
class MockUsage:
    input_tokens: int = 50
    output_tokens: int = 100


@dataclass
class MockTextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class MockMessage:
    content: list[Any] = field(default_factory=list)
    usage: MockUsage = field(default_factory=MockUsage)


class MockClient:
    def __init__(self) -> None:
        self.last_kwargs: dict[str, Any] = {}
        self.calls = 0

    async def create(self, **kwargs: Any) -> MockMessage:
        self.calls += 1
        self.last_kwargs = kwargs
        return MockMessage(content=[MockTextBlock(text="Reasoned answer <confidence>0.95</confidence>")])


def _planner(client: MockClient) -> TierDPlanner:
    registry = ToolRegistry()
    registry.register(EchoTool())
    return TierDPlanner(
        "claude-opus-4-7",
        registry,
        PermissionGate(),
        SafetyEngine(SafetyPolicy(constraints=[])),
        client=client,
        max_steps=50,
    )


async def test_tier_d_extended_thinking_enabled() -> None:
    client = MockClient()
    planner = _planner(client)
    assert planner.extended_thinking_enabled
    await planner.plan(AgentRequest(content="Deliberate carefully"), MemoryContext())
    assert "thinking" in client.last_kwargs
    assert client.last_kwargs["thinking"]["type"] == "enabled"


async def test_tier_d_all_tools_available() -> None:
    client = MockClient()
    planner = _planner(client)
    schemas = planner._tool_schemas()
    assert len(schemas) >= 1


async def test_tier_d_max_steps_configured() -> None:
    planner = _planner(MockClient())
    assert planner._max_steps == 50


async def test_tier_d_returns_reasoning_tier() -> None:
    result = await _planner(MockClient()).plan(
        AgentRequest(content="Should I accept the offer?"),
        MemoryContext(),
    )
    assert result.tier_used == Tier.REASONING
    assert result.confidence == 0.95
