"""Concurrency limits per tier/tool."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

T = TypeVar("T")


class BulkheadFullError(Exception):
    """Bulkhead at capacity."""


@dataclass
class Bulkhead:
    name: str
    limit: int = 10
    _semaphore: asyncio.Semaphore = field(init=False)
    queue_depth: int = 0

    def __post_init__(self) -> None:
        self._semaphore = asyncio.Semaphore(self.limit)

    def metrics(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "limit": self.limit,
            "available": self._semaphore._value,  # noqa: SLF001
            "queue_depth": self.queue_depth,
        }

    async def run(self, fn: Callable[[], Awaitable[T]]) -> T:
        if self._semaphore.locked() and self._semaphore._value == 0:  # noqa: SLF001
            self.queue_depth += 1
            if self.queue_depth > self.limit * 2:
                self.queue_depth -= 1
                raise BulkheadFullError(f"Bulkhead {self.name} full")
        await self._semaphore.acquire()
        self.queue_depth = max(0, self.queue_depth - 1)
        try:
            return await fn()
        finally:
            self._semaphore.release()
