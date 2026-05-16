"""Hard timeouts per tier."""

from __future__ import annotations

import asyncio
import builtins
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from strata.contracts import Tier
from strata.streaming.cancellation import CancellationToken

T = TypeVar("T")


class TimeoutError(Exception):
    """Tier execution exceeded configured timeout."""


@dataclass
class TimeoutEnforcer:
    tier_ms: dict[str, float] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.tier_ms is None:
            self.tier_ms = {
                "tier_a": 100,
                "tier_b": 5000,
                "tier_c": 30000,
                "tier_d": 300000,
            }

    def timeout_for(self, tier: Tier) -> float:
        keys = {
            Tier.PLAYBOOK: "tier_a",
            Tier.SMALL_LLM: "tier_b",
            Tier.FULL_LLM: "tier_c",
            Tier.REASONING: "tier_d",
        }
        key = keys.get(tier, "tier_c")
        return self.tier_ms.get(key, 30000) / 1000.0

    async def run(
        self,
        tier: Tier,
        fn: Callable[[], Awaitable[T]],
        *,
        cancel: CancellationToken | None = None,
    ) -> T:
        if cancel is not None:
            cancel.check()

        async def _wrapped() -> T:
            if cancel is not None:
                cancel.check()
            return await fn()

        try:
            return await asyncio.wait_for(_wrapped(), timeout=self.timeout_for(tier))
        except builtins.TimeoutError as exc:
            msg = f"Timeout after {self.timeout_for(tier)}s for {tier.name}"
            raise TimeoutError(msg) from exc
