"""Tests for the memory hierarchy."""

from __future__ import annotations

import statistics
import time

import pytest

from strata.contracts import AgentRequest
from strata.memory.hierarchy import MemoryStack
from strata.memory.l1_conversation import ConversationBuffer
from strata.memory.l2_backend import InMemorySemanticBackend
from strata.memory.l2_semantic import SemanticCache


async def test_l1_ring_buffer_eviction() -> None:
    buffer = ConversationBuffer(max_turns=3)
    for index in range(5):
        buffer.append("session-1", "user", f"message-{index}")
    turns = buffer.get_turns("session-1")
    assert len(turns) == 3
    assert turns[0][1] == "message-2"


async def test_l2_cache_hit_above_threshold_miss_below() -> None:
    cache = SemanticCache()  # direct cache unit test
    await cache.write("What is the capital of France?", "Paris", {})
    hits = await cache.query("capital of France", top_k=1, threshold=0.5)
    assert hits
    misses = await cache.query("completely unrelated quantum foam", top_k=1, threshold=0.99)
    assert not misses


async def test_memory_stack_gathers_configured_levels_only() -> None:
    stack = MemoryStack(l2=InMemorySemanticBackend())
    request = AgentRequest(content="hello", session_id="s1")
    await stack.l2.write("hello", "hi there", {"confidence": 0.9})

    l0_only = await stack.gather_context(request, ["l0"])
    assert l0_only.l0
    assert not l0_only.l1
    assert not l0_only.l2

    l1_l2 = await stack.gather_context(request, ["l1", "l2"])
    assert not l1_l2.l0
    assert l1_l2.l2


async def test_write_policy_successful_responses_write_to_l2() -> None:
    stack = MemoryStack(l2=InMemorySemanticBackend(), l2_write_confidence_threshold=0.85)
    request = AgentRequest(content="favorite color?", session_id="s2")
    await stack.write(request, "blue", {"confidence": 0.9, "success": True})
    hits = await stack.l2.query("favorite color", top_k=1, threshold=0.5)
    assert hits

    await stack.write(request, "red", {"confidence": 0.5, "success": True})
    hits = await stack.l2.query("favorite color", top_k=1, threshold=0.5)
    assert hits
    assert hits[0].response_text == "blue"


@pytest.mark.slow
async def test_l2_query_p99_under_50ms_for_10k_entries() -> None:
    cache = SemanticCache()
    for index in range(10_000):
        await cache.write(f"question {index}", f"answer {index}", {})
    for _ in range(5):
        await cache.query("question 9999", top_k=5, threshold=0.0)
    latencies: list[float] = []
    for _ in range(100):
        start = time.perf_counter()
        await cache.query("question 9999", top_k=5, threshold=0.0)
        latencies.append((time.perf_counter() - start) * 1000)
    p99 = statistics.quantiles(latencies, n=100)[98]
    assert p99 < 50.0
