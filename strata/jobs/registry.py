"""Job handler registration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Protocol


class JobResult(dict[str, Any]):
    """Job execution result payload."""


class JobHandler(Protocol):
    async def handle(self, payload: dict[str, Any]) -> JobResult: ...


@dataclass
class JobRegistry:
    _handlers: dict[str, JobHandler] | None = None

    def __post_init__(self) -> None:
        if self._handlers is None:
            self._handlers = {}

    def register(self, job_type: str, handler: JobHandler) -> None:
        assert self._handlers is not None
        self._handlers[job_type] = handler

    def get(self, job_type: str) -> JobHandler | None:
        assert self._handlers is not None
        return self._handlers.get(job_type)

    def types(self) -> list[str]:
        assert self._handlers is not None
        return list(self._handlers.keys())


def _stub_handler(name: str) -> JobHandler:
    class _H:
        async def handle(self, payload: dict[str, Any]) -> JobResult:
            return JobResult(status="ok", job_type=name, payload=payload)

    return _H()


def build_default_registry() -> JobRegistry:
    reg = JobRegistry()
    for job_type in (
        "eval.continuous",
        "drift.check",
        "distillation.collect",
        "distillation.train",
        "distillation.evaluate",
        "active.sample",
        "playbook.promote",
        "cost.forecast",
        "cleanup.old_traces",
        "cleanup.expired_cache",
    ):
        reg.register(job_type, _stub_handler(job_type))
    return reg
