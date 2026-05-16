"""Request cancellation tokens checked at orchestration checkpoints."""

from __future__ import annotations

import asyncio
import time


class CancellationToken:
    """Cooperative cancellation for streaming requests."""

    def __init__(self) -> None:
        self._event = asyncio.Event()
        self._cancelled_at: float | None = None
        self.partial_cost_dollars: float = 0.0

    def cancel(self) -> None:
        if not self._event.is_set():
            self._cancelled_at = time.perf_counter()
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self.is_cancelled:
            msg = "Request cancelled"
            raise CancelledError(msg)

    def record_cost(self, dollars: float) -> None:
        self.partial_cost_dollars += dollars

    async def wait_cancelled(self, timeout: float = 0.1) -> bool:
        try:
            await asyncio.wait_for(self._event.wait(), timeout=timeout)
            return True
        except TimeoutError:
            return False


class CancelledError(Exception):
    """Raised when a cancelled request reaches a checkpoint."""
