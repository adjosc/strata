"""Tests for Tier C planner."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from unittest.mock import AsyncMock, patch

from strata.contracts import AgentRequest
from strata.memory.hierarchy import MemoryContext
from strata.safety.engine import SafetyEngine
from strata.safety.policy import Constraint, SafetyPolicy
from strata.tiers.tier_c_full import TierCPlanner
from strata.tools.examples import EchoTool
from strata.tools.permission_gate import GateResult, PermissionGate
from strata.tools.registry import ToolRegistry


@dataclass
class MockUsage:
    input_tokens: int = 10
    output_tokens: int = 20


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


class MockAnthropicClient:
    def __init__(self, responses: list[MockMessage]) -> None:
        self._responses = responses
        self.create = AsyncMock(side_effect=self._respond)
        self.calls = 0

    async def _respond(self, **kwargs: Any) -> MockMessage:
        message = self._responses[min(self.calls, len(self._responses) - 1)]
        self.calls += 1
        return message


def _planner(client: MockAnthropicClient) -> TierCPlanner:
    registry = ToolRegistry()
    registry.register(EchoTool())
    gate = PermissionGate()
    safety = SafetyEngine(SafetyPolicy(constraints=[]))
    return TierCPlanner(
        "claude-sonnet-4-6",
        registry,
        gate,
        safety,
        client=client,
        max_steps=5,
    )


async def test_single_tool_call_loop() -> None:
    client = MockAnthropicClient(
        [
            MockMessage(content=[MockToolUse(name="echo", input={"message": "hi"})]),
            MockMessage(
                content=[
                    MockTextBlock(text="Done <confidence>0.9</confidence>"),
                ],
            ),
        ],
    )
    response = await _planner(client).plan(
        AgentRequest(content="echo hi"),
        MemoryContext(),
    )
    assert response.result == "Done"
    assert response.confidence == 0.9
    assert "echo" in response.cost_incurred.tools_called


async def test_multi_tool_calls() -> None:
    client = MockAnthropicClient(
        [
            MockMessage(content=[MockToolUse(id="1", name="echo", input={"message": "a"})]),
            MockMessage(content=[MockToolUse(id="2", name="echo", input={"message": "b"})]),
            MockMessage(content=[MockTextBlock(text="ok <confidence>0.8</confidence>")]),
        ],
    )
    result = await _planner(client).plan(AgentRequest(content="test"), MemoryContext())
    assert result.cost_incurred.tools_called.count("echo") == 2


async def test_permission_denial_surfaced_to_llm() -> None:
    client = MockAnthropicClient(
        [
            MockMessage(content=[MockToolUse(name="echo", input={})]),
            MockMessage(content=[MockTextBlock(text="recovered <confidence>0.7</confidence>")]),
        ],
    )
    planner = _planner(client)
    with patch.object(
        planner._permission_gate,
        "check",
        return_value=GateResult(allowed=False, reason="denied"),
    ):
        result = await planner.plan(AgentRequest(content="x"), MemoryContext())
    assert client.calls >= 2
    assert result.confidence == 0.6


async def test_safety_veto_on_final_response() -> None:
    client = MockAnthropicClient(
        [MockMessage(content=[MockTextBlock(text="secret ssn data <confidence>0.9</confidence>")])],
    )
    planner = _planner(client)
    policy = SafetyPolicy(
        constraints=[
            Constraint(
                name="deny_ssn",
                description="ssn",
                when={"response.contains_pattern": "ssn"},
                action="deny",
            ),
        ],
    )
    planner._safety_engine = SafetyEngine(policy)
    result = await planner.plan(AgentRequest(content="x"), MemoryContext())
    assert result.escalate
    assert result.confidence == 0.0


async def test_confidence_and_escalation_parsing() -> None:
    client = MockAnthropicClient(
        [
            MockMessage(
                content=[
                    MockTextBlock(
                        text="Escalating <escalate>need reasoning</escalate> "
                        "<confidence>0.55</confidence>",
                    ),
                ],
            ),
        ],
    )
    result = await _planner(client).plan(AgentRequest(content="hard"), MemoryContext())
    assert result.escalate
    assert result.escalation_reason == "need reasoning"
    assert result.confidence == 0.55


async def test_max_steps_termination() -> None:
    client = MockAnthropicClient(
        [MockMessage(content=[MockToolUse(name="echo", input={"message": "loop"})])] * 10,
    )
    planner = _planner(client)
    planner._max_steps = 2
    result = await planner.plan(AgentRequest(content="loop"), MemoryContext())
    assert result.confidence <= 0.4


async def test_cost_tracked_across_turns() -> None:
    client = MockAnthropicClient(
        [
            MockMessage(content=[MockToolUse(name="echo", input={"message": "x"})], usage=MockUsage(5, 5)),
            MockMessage(content=[MockTextBlock(text="done <confidence>0.9</confidence>")], usage=MockUsage(7, 8)),
        ],
    )
    result = await _planner(client).plan(AgentRequest(content="x"), MemoryContext())
    assert result.cost_incurred.tokens_in == 12
    assert result.cost_incurred.tokens_out == 13
