"""Circuit breaker with CLOSED / OPEN / HALF_OPEN states."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, TypeVar

T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(Exception):
    """Raised when the circuit is open and calls are short-circuited."""


@dataclass
class CircuitBreaker:
    """Per-dependency circuit breaker."""

    name: str
    failure_threshold: int = 5
    failure_rate: float = 0.5
    window_seconds: float = 60.0
    recovery_timeout: float = 30.0
    half_open_max: int = 1
    state: CircuitState = CircuitState.CLOSED
    _failures: deque[float] = field(default_factory=deque)
    _opened_at: float | None = None
    _half_open_attempts: int = 0
    last_state_change: float = field(default_factory=time.time)

    def metrics(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": len(self._failures),
            "last_state_change": self.last_state_change,
        }

    def _prune(self) -> None:
        cutoff = time.time() - self.window_seconds
        while self._failures and self._failures[0] < cutoff:
            self._failures.popleft()

    def _trip(self) -> None:
        self.state = CircuitState.OPEN
        self._opened_at = time.time()
        self.last_state_change = time.time()

    def _maybe_recover(self) -> None:
        if self.state != CircuitState.OPEN or self._opened_at is None:
            return
        if time.time() - self._opened_at >= self.recovery_timeout:
            self.state = CircuitState.HALF_OPEN
            self._half_open_attempts = 0
            self.last_state_change = time.time()

    def record_success(self) -> None:
        self._maybe_recover()
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.CLOSED
            self._failures.clear()
            self._opened_at = None
            self.last_state_change = time.time()
        elif self.state == CircuitState.CLOSED:
            self._failures.clear()

    def record_failure(self) -> None:
        now = time.time()
        self._failures.append(now)
        self._prune()
        if self.state == CircuitState.HALF_OPEN:
            self._trip()
            return
        if len(self._failures) >= self.failure_threshold:
            rate = len(self._failures) / max(1, self.failure_threshold)
            if rate >= self.failure_rate:
                self._trip()

    async def call(self, fn: Callable[[], Awaitable[T]]) -> T:
        self._maybe_recover()
        if self.state == CircuitState.OPEN:
            raise CircuitOpenError(f"Circuit {self.name} is open")
        if self.state == CircuitState.HALF_OPEN:
            if self._half_open_attempts >= self.half_open_max:
                raise CircuitOpenError(f"Circuit {self.name} half-open limit")
            self._half_open_attempts += 1
        try:
            result = await fn()
        except Exception:
            self.record_failure()
            raise
        self.record_success()
        return result
