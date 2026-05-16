"""Exponential backoff retry with jitter."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")


class RetryableError(Exception):
    """Explicitly retryable failure."""


@dataclass
class RetryHandler:
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 10.0
    jitter_factor: float = 0.2

    def _delay(self, attempt: int) -> float:
        delay = min(self.max_delay, self.base_delay * (2**attempt))
        jitter = delay * self.jitter_factor * random.random()
        return float(delay + jitter)

    async def run(
        self,
        fn: Callable[[], Awaitable[T]],
        *,
        is_retryable: Callable[[Exception], bool] | None = None,
    ) -> T:
        last_exc: Exception | None = None
        for attempt in range(self.max_attempts):
            try:
                return await fn()
            except Exception as exc:
                last_exc = exc
                retryable = isinstance(exc, RetryableError)
                if is_retryable is not None:
                    retryable = retryable or is_retryable(exc)
                if not retryable or attempt + 1 >= self.max_attempts:
                    raise
                await asyncio.sleep(self._delay(attempt))
        assert last_exc is not None
        raise last_exc
