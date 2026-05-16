"""Wires resilience primitives for orchestrator integration."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

from strata.contracts import Tier
from strata.resilience.bulkhead import Bulkhead
from strata.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError
from strata.resilience.fallback import FallbackChain
from strata.resilience.retry import RetryHandler
from strata.resilience.timeout import TimeoutEnforcer
from strata.streaming.cancellation import CancellationToken

T = TypeVar("T")


@dataclass
class ResilienceCoordinator:
    """Registry of breakers, bulkheads, retries, and timeouts."""

    breakers: dict[str, CircuitBreaker] = field(default_factory=dict)
    bulkheads: dict[str, Bulkhead] = field(default_factory=dict)
    retry: RetryHandler = field(default_factory=RetryHandler)
    timeout: TimeoutEnforcer = field(default_factory=TimeoutEnforcer)
    fallback: FallbackChain = field(default_factory=FallbackChain)

    @classmethod
    def from_config(cls, raw: dict[str, Any] | None) -> ResilienceCoordinator:
        if not raw:
            return cls.default()
        coord = cls()
        cb_cfg = raw.get("circuit_breakers", {})
        if isinstance(cb_cfg, dict):
            for name, cfg in cb_cfg.items():
                if isinstance(cfg, dict):
                    coord.breakers[name] = CircuitBreaker(
                        name=name,
                        failure_threshold=int(cfg.get("failure_threshold", 5)),
                        failure_rate=float(cfg.get("failure_rate", 0.5)),
                        window_seconds=float(cfg.get("window_seconds", 60)),
                        recovery_timeout=float(cfg.get("recovery_timeout", 30)),
                    )
        bh_cfg = raw.get("bulkheads", {})
        if isinstance(bh_cfg, dict):
            for name, limit in bh_cfg.items():
                coord.bulkheads[name] = Bulkhead(name=name, limit=int(limit))
        retries = raw.get("retries", {})
        if isinstance(retries, dict) and "llm_call" in retries:
            llm = retries["llm_call"]
            if isinstance(llm, dict):
                coord.retry = RetryHandler(
                    max_attempts=int(llm.get("max_attempts", 3)),
                    base_delay=float(llm.get("base_delay", 1.0)),
                    max_delay=float(llm.get("max_delay", 10.0)),
                )
        timeouts = raw.get("timeouts", {})
        if isinstance(timeouts, dict):
            coord.timeout = TimeoutEnforcer(tier_ms={k: float(v) for k, v in timeouts.items()})
        coord.fallback = FallbackChain.from_config(raw.get("fallback"))
        return coord

    @classmethod
    def default(cls) -> ResilienceCoordinator:
        coord = cls()
        for name in ("tier_b", "tier_c", "tier_d", "memory_l2", "llm_api"):
            coord.breakers[name] = CircuitBreaker(name=name)
        for name, limit in (("tier_b", 100), ("tier_c", 50), ("tier_d", 10)):
            coord.bulkheads[name] = Bulkhead(name=name, limit=limit)
        return coord

    def breaker_for_tier(self, tier: Tier) -> CircuitBreaker:
        key = {Tier.SMALL_LLM: "tier_b", Tier.FULL_LLM: "tier_c", Tier.REASONING: "tier_d"}.get(
            tier,
            "llm_api",
        )
        return self.breakers.setdefault(key, CircuitBreaker(name=key))

    def bulkhead_for_tier(self, tier: Tier) -> Bulkhead:
        key = {Tier.SMALL_LLM: "tier_b", Tier.FULL_LLM: "tier_c", Tier.REASONING: "tier_d"}.get(
            tier,
            "tier_c",
        )
        return self.bulkheads.setdefault(key, Bulkhead(name=key, limit=10))

    async def execute_tier(
        self,
        tier: Tier,
        fn: Callable[[], Awaitable[T]],
        *,
        cancel: CancellationToken | None = None,
    ) -> T:
        breaker = self.breaker_for_tier(tier)
        bulkhead = self.bulkhead_for_tier(tier)

        async def _inner() -> T:
            return await self.timeout.run(tier, fn, cancel=cancel)

        async def _with_retry() -> T:
            def _retryable(exc: Exception) -> bool:
                return not isinstance(exc, CircuitOpenError)

            return await self.retry.run(_inner, is_retryable=_retryable)

        return await bulkhead.run(lambda: breaker.call(_with_retry))

    def degraded_status(self) -> dict[str, Any]:
        return {
            "circuit_breakers": [b.metrics() for b in self.breakers.values()],
            "bulkheads": [b.metrics() for b in self.bulkheads.values()],
        }
