"""Resilience primitive tests."""

from __future__ import annotations

import asyncio

import pytest

from strata.resilience.bulkhead import Bulkhead, BulkheadFullError
from strata.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError, CircuitState
from strata.resilience.fallback import FallbackChain
from strata.resilience.retry import RetryHandler, RetryableError
from strata.resilience.timeout import TimeoutEnforcer, TimeoutError
from strata.contracts import Tier


@pytest.mark.asyncio
async def test_circuit_breaker_trips() -> None:
    cb = CircuitBreaker(name="test", failure_threshold=2, recovery_timeout=60)

    async def fail() -> None:
        raise RuntimeError("boom")

    for _ in range(2):
        with pytest.raises(RuntimeError):
            await cb.call(fail)
    assert cb.state == CircuitState.OPEN
    with pytest.raises(CircuitOpenError):
        await cb.call(fail)


@pytest.mark.asyncio
async def test_circuit_breaker_recovers() -> None:
    cb = CircuitBreaker(name="t", failure_threshold=1, recovery_timeout=0.01)

    async def fail() -> None:
        raise RuntimeError("x")

    with pytest.raises(RuntimeError):
        await cb.call(fail)
    await asyncio.sleep(0.02)
    cb._maybe_recover()  # noqa: SLF001
    assert cb.state == CircuitState.HALF_OPEN


@pytest.mark.asyncio
async def test_retry_exponential() -> None:
    attempts = 0
    handler = RetryHandler(max_attempts=3, base_delay=0.01, max_delay=0.05)

    async def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise RetryableError("retry")
        return "ok"

    result = await handler.run(flaky)
    assert result == "ok"
    assert attempts == 3


def test_fallback_chain_order() -> None:
    chain = FallbackChain()
    nxt = chain.next_tier(Tier.SMALL_LLM)
    assert nxt == Tier.FULL_LLM


@pytest.mark.asyncio
async def test_timeout_enforced() -> None:
    enforcer = TimeoutEnforcer(tier_ms={"tier_b": 50})

    async def slow() -> str:
        await asyncio.sleep(0.2)
        return "done"

    with pytest.raises(TimeoutError):
        await enforcer.run(Tier.SMALL_LLM, slow)


@pytest.mark.asyncio
async def test_bulkhead_accepts_within_limit() -> None:
    bh = Bulkhead(name="t", limit=2)

    async def work() -> str:
        return "ok"

    assert await bh.run(work) == "ok"
    assert await bh.run(work) == "ok"
