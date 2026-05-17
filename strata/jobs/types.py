"""Job handler types."""

from __future__ import annotations

from typing import Any, Protocol


class JobResult(dict[str, Any]):
    """Job execution result payload."""


class JobHandler(Protocol):
    async def handle(self, payload: dict[str, Any]) -> JobResult: ...
