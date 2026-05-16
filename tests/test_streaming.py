"""Streaming and cancellation tests."""

from __future__ import annotations

import asyncio

import pytest

from dataclasses import dataclass, field
from typing import Any

from strata.contracts import AgentRequest
from strata.factory import build_orchestrator
from strata.streaming.cancellation import CancellationToken
from strata.streaming.events import StreamEventType


@dataclass
class MockUsage:
    input_tokens: int = 5
    output_tokens: int = 10


@dataclass
class MockTextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class MockMessage:
    content: list[Any] = field(default_factory=list)
    usage: MockUsage = field(default_factory=MockUsage)


class MockAnthropicClient:
    async def create(self, **kwargs: Any) -> MockMessage:
        return MockMessage(content=[MockTextBlock(text="ok <confidence>0.9</confidence>")])


@pytest.fixture
def orchestrator():
    return build_orchestrator(client=MockAnthropicClient())


@pytest.mark.asyncio
async def test_stream_events_order(orchestrator) -> None:
    request = AgentRequest(content="Hello!")
    types: list[str] = []
    async for event in orchestrator.handle_stream(request):
        types.append(event.type)
    assert types[0] == StreamEventType.REQUEST_RECEIVED
    assert StreamEventType.ROUTING_DECISION in types
    assert StreamEventType.RESPONSE_COMPLETED in types


@pytest.mark.asyncio
async def test_cancellation_emits_cancelled(orchestrator) -> None:
    token = CancellationToken()
    request = AgentRequest(content="Hello!")
    token.cancel()

    seen_cancelled = False
    async for event in orchestrator.handle_stream(request, cancel=token):
        if event.type == StreamEventType.CANCELLED:
            seen_cancelled = True
    assert seen_cancelled


@pytest.mark.asyncio
async def test_handle_backward_compatible(orchestrator) -> None:
    response = await orchestrator.handle(AgentRequest(content="Hello!"))
    assert response.content


@pytest.mark.asyncio
async def test_partial_cost_on_cancel(orchestrator) -> None:
    token = CancellationToken()
    token.record_cost(0.05)
    token.cancel()
    async for event in orchestrator.handle_stream(AgentRequest(content="x"), cancel=token):
        if event.type == StreamEventType.CANCELLED:
            assert event.data.get("partial_cost") == pytest.approx(0.05)


@pytest.mark.asyncio
async def test_backpressure_drops_fine_events() -> None:
    from strata.streaming.events import COARSE_EVENTS, StreamEvent, StreamEventType

    fine = StreamEvent(type=StreamEventType.RESPONSE_TOKEN, trace_id="t", data={})
    coarse = StreamEvent(type=StreamEventType.TIER_ENTERED, trace_id="t", data={})
    assert not fine.is_coarse()
    assert coarse.is_coarse()
    assert StreamEventType.RESPONSE_TOKEN not in COARSE_EVENTS
