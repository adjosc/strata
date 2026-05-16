"""Regression tests for trace ContextVar lifecycle (Prompt 38)."""

from __future__ import annotations

import asyncio

import pytest

from strata.contracts import AgentRequest
from strata.observability import trace_context, trace_id_var
from strata.streaming.events import StreamEventType


@pytest.mark.asyncio
async def test_concurrent_trace_contexts_isolated() -> None:
    seen: list[str | None] = []

    async def worker(tid: str) -> None:
        async with trace_context(tid):
            await asyncio.sleep(0.01)
            seen.append(trace_id_var.get())

    await asyncio.gather(worker("a"), worker("b"), worker("c"))
    assert set(seen) == {"a", "b", "c"}


@pytest.mark.asyncio
async def test_handle_stream_lifecycle_events(mock_orchestrator) -> None:
    request = AgentRequest(content="Hello!")
    types: list[StreamEventType] = []
    async for event in mock_orchestrator.handle_stream(request):
        types.append(event.type)
    assert StreamEventType.REQUEST_RECEIVED in types
    assert StreamEventType.ROUTING_DECISION in types
    assert StreamEventType.RESPONSE_COMPLETED in types


@pytest.mark.asyncio
async def test_generator_close_no_contextvar_error(mock_orchestrator) -> None:
    request = AgentRequest(content="Hi")
    gen = mock_orchestrator.handle_stream(request)
    await gen.__anext__()
    await gen.aclose()
