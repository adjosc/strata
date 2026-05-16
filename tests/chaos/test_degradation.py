"""Chaos scenarios for graceful degradation."""

from __future__ import annotations

import pytest

from strata.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError, CircuitState
from strata.resilience.coordinator import ResilienceCoordinator


@pytest.mark.asyncio
async def test_llm_outage_short_circuits() -> None:
    coord = ResilienceCoordinator.default()
    breaker = coord.breakers["tier_c"]

    async def fail() -> str:
        raise RuntimeError("503")

    for _ in range(5):
        with pytest.raises(RuntimeError):
            await breaker.call(fail)
    assert breaker.state == CircuitState.OPEN
    with pytest.raises(CircuitOpenError):
        await breaker.call(fail)


@pytest.mark.asyncio
async def test_degraded_status_exposed() -> None:
    coord = ResilienceCoordinator.default()
    status = coord.degraded_status()
    assert "circuit_breakers" in status
    assert "bulkheads" in status
