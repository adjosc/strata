"""Tests for Tier A playbook executor."""

from __future__ import annotations

import statistics
import time
from pathlib import Path

import pytest

from strata.contracts import AgentRequest
from strata.memory.hierarchy import MemoryContext
from strata.tiers.tier_a_playbook import Playbook, PlaybookExecutor, Trigger
from strata.tools.examples import EchoTool
from strata.tools.registry import ToolRegistry


@pytest.fixture
def executor() -> PlaybookExecutor:
    registry = ToolRegistry()
    registry.register(EchoTool())
    playbook_executor = PlaybookExecutor(registry)
    playbook_executor.load_playbooks_from_dir(str(Path(__file__).resolve().parents[1] / "playbooks"))
    return playbook_executor


async def test_trigger_keyword_and_intent_matching(executor: PlaybookExecutor) -> None:
    playbook = Playbook(
        name="test",
        description="",
        triggers=[Trigger(intent="meta.system", keywords=["hello"])],
        initial_state="respond",
        states=[
            __import__(
                "strata.tiers.tier_a_playbook",
                fromlist=["PlaybookState"],
            ).PlaybookState(name="respond", action="respond", response_template="hi"),
        ],
    )
    assert executor._matches_playbook(playbook, "hello world", "meta.system")
    assert not executor._matches_playbook(playbook, "hello world", "qa.factual")


async def test_trigger_regex_matching(executor: PlaybookExecutor) -> None:
    playbook = Playbook(
        name="regex",
        description="",
        triggers=[Trigger(regex=r"^ping\d+$", keywords=[])],
        initial_state="respond",
        states=[
            __import__(
                "strata.tiers.tier_a_playbook",
                fromlist=["PlaybookState"],
            ).PlaybookState(name="respond", action="respond", response_template="pong"),
        ],
    )
    assert executor._matches_playbook(playbook, "ping123", "")


async def test_example_playbooks_execute(executor: PlaybookExecutor) -> None:
    greeting = AgentRequest(content="Hello!", metadata={"intent": "meta.system"})
    result = await executor.plan(greeting, MemoryContext())
    assert "Hello" in result.result

    echo = AgentRequest(content="please echo this")
    echo_result = await executor.plan(echo, MemoryContext())
    assert echo_result.result == "please echo this"

    ts = AgentRequest(content="what time is it?")
    ts_result = await executor.plan(ts, MemoryContext())
    assert "UTC" in ts_result.result


async def test_failed_tool_call_triggers_escalation() -> None:
    registry = ToolRegistry()
    executor = PlaybookExecutor(registry)
    playbook = Playbook(
        name="broken",
        description="",
        triggers=[Trigger(keywords=["broken"])],
        initial_state="call",
        states=[
            __import__(
                "strata.tiers.tier_a_playbook",
                fromlist=["PlaybookState"],
            ).PlaybookState(
                name="call",
                action="call_tool",
                tool_name="missing",
                next_state="done",
            ),
        ],
    )
    result = await executor.execute(
        playbook,
        AgentRequest(content="broken tool"),
        MemoryContext(),
    )
    assert result.escalate
    assert result.confidence == 0.0


async def test_playbook_p99_latency_under_5ms(executor: PlaybookExecutor) -> None:
    request = AgentRequest(content="Hello!", metadata={"intent": "meta.system"})
    latencies: list[float] = []
    for _ in range(50):
        start = time.perf_counter()
        await executor.plan(request, MemoryContext())
        latencies.append((time.perf_counter() - start) * 1000)
    assert statistics.quantiles(latencies, n=100)[98] < 5.0
