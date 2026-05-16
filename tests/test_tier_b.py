"""Tests for Tier B small LLM planner."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from strata.contracts import AgentRequest, Tier
from strata.memory.hierarchy import MemoryContext
from strata.safety.engine import SafetyEngine
from strata.safety.policy import SafetyPolicy
from strata.tiers.llm_planner_base import AnthropicMessagesClient
from strata.tiers.tier_b_small import TierBPlanner
from strata.tools.examples import EchoTool, MockEmailTool
from strata.tools.permission_gate import PermissionGate
from strata.tools.registry import RiskClass, ToolRegistry


@dataclass
class MockUsage:
    input_tokens: int = 5
    output_tokens: int = 10


@dataclass
class MockTextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class MockToolUse:
    type: str = "tool_use"
    id: str = "toolu_1"
    name: str = "echo"
    input: dict[str, Any] = field(default_factory=dict)


@dataclass
class MockMessage:
    content: list[Any] = field(default_factory=list)
    usage: MockUsage = field(default_factory=MockUsage)


class MockClient:
    def __init__(self, responses: list[MockMessage]) -> None:
        self._responses = responses
        self.calls = 0

    async def create(self, **kwargs: Any) -> MockMessage:
        message = self._responses[min(self.calls, len(self._responses) - 1)]
        self.calls += 1
        return message


def _planner(client: AnthropicMessagesClient) -> TierBPlanner:
    registry = ToolRegistry()
    registry.register(EchoTool())
    registry.register(MockEmailTool())
    return TierBPlanner(
        "claude-haiku-4-5",
        registry,
        PermissionGate(),
        SafetyEngine(SafetyPolicy(constraints=[])),
        client=client,
        max_steps=5,
    )


async def test_tier_b_filters_high_risk_tools() -> None:
    planner = _planner(MockClient([MockMessage()]))
    tools = planner.filter_tools(planner._tool_registry.all())
    assert all(tool.meta.risk_class == RiskClass.LOW for tool in tools)
    assert not any(tool.meta.name == "send_email" for tool in tools)


async def test_tier_b_max_steps_respected() -> None:
    client = MockClient(
        [MockMessage(content=[MockToolUse(name="echo", input={"message": "x"})])] * 10,
    )
    planner = _planner(client)
    result = await planner.plan(AgentRequest(content="loop"), MemoryContext())
    assert client.calls <= 5
    assert result.confidence <= 0.4


async def test_tier_b_single_tool_call() -> None:
    client = MockClient(
        [
            MockMessage(content=[MockToolUse(name="echo", input={"message": "hi"})]),
            MockMessage(content=[MockTextBlock(text="ok <confidence>0.9</confidence>")]),
        ],
    )
    result = await _planner(client).plan(AgentRequest(content="hi"), MemoryContext())
    assert result.tier_used == Tier.SMALL_LLM
    assert "echo" in result.cost_incurred.tools_called
