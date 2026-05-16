"""Per-request reflection and learning hooks."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from strata.contracts import AgentRequest, AgentResponse, Tier, TierResponse
from strata.observability import get_logger

logger = get_logger(__name__)

Outcome = Literal["success", "partial", "failure"]


class RouterFeedback(BaseModel):
    """Router training signal from a completed request."""

    request_content: str
    predicted_tier: Tier
    actual_terminal_tier: Tier
    outcome: Outcome
    trace_id: str


class ReflectionResult(BaseModel):
    """Outcome of post-request reflection."""

    outcome: Outcome
    cache_written: bool
    router_feedback: RouterFeedback | None = None
    promotion_candidate: bool = False


ReflectionHook = Callable[[ReflectionResult, AgentRequest, AgentResponse], Awaitable[None]]


class RouterFeedbackStore:
    """Append-only log for router retraining."""

    def __init__(self, path: str = "data/router_feedback.jsonl") -> None:
        self._path = Path(path)

    def append(self, feedback: RouterFeedback) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(feedback.model_dump_json() + "\n")

    def read_all(self) -> list[RouterFeedback]:
        if not self._path.exists():
            return []
        entries: list[RouterFeedback] = []
        for line in self._path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append(RouterFeedback.model_validate(json.loads(line)))
        return entries


@dataclass
class ReflectionEngine:
    """Classifies outcomes and emits learning signals."""

    router_feedback_store: RouterFeedbackStore = field(default_factory=RouterFeedbackStore)
    hooks: list[ReflectionHook] = field(default_factory=list)
    cache_confidence_threshold: float = 0.85
    outcome_confidence_threshold: float = 0.7

    def register_hook(self, hook: ReflectionHook) -> None:
        self.hooks.append(hook)

    async def reflect(
        self,
        request: AgentRequest,
        response: AgentResponse,
        trace_history: list[TierResponse[Any]],
        *,
        predicted_tier: Tier | None = None,
    ) -> ReflectionResult:
        terminal = response.trace
        outcome = self._classify_outcome(terminal, trace_history)
        cache_written = (
            outcome == "success"
            and terminal.confidence >= self.cache_confidence_threshold
            and not terminal.escalate
        )

        router_feedback = self._router_feedback(
            request,
            terminal,
            outcome,
            predicted_tier=predicted_tier or terminal.tier_used,
        )
        if router_feedback is not None:
            self.router_feedback_store.append(router_feedback)

        promotion_candidate = self._promotion_candidate(trace_history, terminal)

        result = ReflectionResult(
            outcome=outcome,
            cache_written=cache_written,
            router_feedback=router_feedback,
            promotion_candidate=promotion_candidate,
        )

        for hook in self.hooks:
            await hook(result, request, response)

        return result

    def _classify_outcome(
        self,
        terminal: TierResponse[Any],
        history: list[TierResponse[Any]],
    ) -> Outcome:
        if any(
            step.escalation_reason and "budget exhausted" in step.escalation_reason.lower()
            for step in history
        ):
            return "failure"
        if terminal.safety_flags and terminal.escalate and terminal.confidence > 0.5:
            return "partial"
        if terminal.confidence >= self.outcome_confidence_threshold and not terminal.escalate:
            return "success"
        if terminal.confidence >= 0.4:
            return "partial"
        return "failure"

    def _router_feedback(
        self,
        request: AgentRequest,
        terminal: TierResponse[Any],
        outcome: Outcome,
        *,
        predicted_tier: Tier,
    ) -> RouterFeedback | None:
        actual = terminal.tier_used
        if predicted_tier == actual and outcome == "success":
            return None
        easy_tiers = {Tier.PLAYBOOK, Tier.SMALL_LLM}
        hard_tiers = {Tier.FULL_LLM, Tier.REASONING}
        under_routed = predicted_tier in easy_tiers and actual in hard_tiers
        over_routed = predicted_tier in hard_tiers and actual in easy_tiers and outcome == "success"
        if not under_routed and not over_routed:
            return None
        return RouterFeedback(
            request_content=request.content,
            predicted_tier=predicted_tier,
            actual_terminal_tier=actual,
            outcome=outcome,
            trace_id=request.trace_id,
        )

    def _promotion_candidate(
        self,
        history: list[TierResponse[Any]],
        terminal: TierResponse[Any],
    ) -> bool:
        tier_c_steps = [step for step in history if step.tier_used == Tier.FULL_LLM]
        if not tier_c_steps:
            return False
        return (
            terminal.confidence >= 0.85
            and not terminal.escalate
            and len(tier_c_steps) >= 1
            and len(terminal.cost_incurred.tools_called) > 0
        )


async def run_reflection_background(
    engine: ReflectionEngine,
    request: AgentRequest,
    response: AgentResponse,
    history: list[TierResponse[Any]],
    *,
    predicted_tier: Tier | None = None,
) -> None:
    """Fire-and-forget reflection with error logging."""
    try:
        await engine.reflect(request, response, history, predicted_tier=predicted_tier)
    except Exception as exc:  # noqa: BLE001
        logger.exception("reflection_failed", error=str(exc), trace_id=request.trace_id)


def schedule_reflection(
    engine: ReflectionEngine,
    request: AgentRequest,
    response: AgentResponse,
    history: list[TierResponse[Any]],
    *,
    predicted_tier: Tier | None = None,
) -> asyncio.Task[None]:
    """Schedule non-blocking reflection."""
    return asyncio.create_task(
        run_reflection_background(
            engine,
            request,
            response,
            history,
            predicted_tier=predicted_tier,
        ),
    )
