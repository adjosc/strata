"""Job handler registration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from strata.jobs.types import JobHandler, JobResult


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
    from strata.jobs.handlers import (
        DistillationCollectHandler,
        DistillationEvaluateHandler,
        DistillationTrainHandler,
        EvalContinuousHandler,
        RouterRetrainHandler,
        TrainingRunHandler,
        TriageTrainingHandler,
    )

    reg = JobRegistry()
    reg.register("training.run", TrainingRunHandler())
    reg.register("training.triage", TriageTrainingHandler())
    reg.register("router.retrain", RouterRetrainHandler())
    reg.register("distillation.collect", DistillationCollectHandler())
    reg.register("distillation.train", DistillationTrainHandler())
    reg.register("distillation.evaluate", DistillationEvaluateHandler())
    reg.register("eval.continuous", EvalContinuousHandler())
    reg.register("eval.run", EvalContinuousHandler())
    for job_type in (
        "drift.check",
        "active.sample",
        "playbook.promote",
        "cost.forecast",
        "cleanup.old_traces",
        "cleanup.expired_cache",
    ):
        reg.register(job_type, _stub_handler(job_type))
    return reg
