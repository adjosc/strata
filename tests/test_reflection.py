"""Tests for reflection engine."""

from __future__ import annotations

from strata.contracts import AgentRequest, AgentResponse, CostRecord, Tier, tier_response
from strata.reflection import ReflectionEngine, RouterFeedbackStore, run_reflection_background


def _trace(
    *,
    confidence: float = 0.9,
    escalate: bool = False,
    tier: Tier = Tier.FULL_LLM,
    tools: list[str] | None = None,
):
    return tier_response(
        result="answer",
        confidence=confidence,
        escalate=escalate,
        cost_incurred=CostRecord(tools_called=tools or []),
        tier_used=tier,
        trace_id="t1",
    )


async def test_outcome_classification() -> None:
    engine = ReflectionEngine()
    success = await engine.reflect(
        AgentRequest(content="hi"),
        AgentResponse(content="ok", trace=_trace(confidence=0.9)),
        [_trace(confidence=0.9)],
        predicted_tier=Tier.FULL_LLM,
    )
    assert success.outcome == "success"

    exhausted = tier_response(
        result="answer",
        confidence=0.2,
        escalate=True,
        escalation_reason="Escalation budget exhausted",
        cost_incurred=CostRecord(),
        tier_used=Tier.FULL_LLM,
        trace_id="t1",
    )
    failure = await engine.reflect(
        AgentRequest(content="hi"),
        AgentResponse(content="ok", trace=exhausted),
        [_trace(confidence=0.2, escalate=True, tier=Tier.SMALL_LLM), exhausted],
        predicted_tier=Tier.SMALL_LLM,
    )
    assert failure.outcome == "failure"


async def test_cache_write_decision_threshold() -> None:
    engine = ReflectionEngine(cache_confidence_threshold=0.85)
    high = await engine.reflect(
        AgentRequest(content="x"),
        AgentResponse(content="y", trace=_trace(confidence=0.9)),
        [],
    )
    assert high.cache_written

    low = await engine.reflect(
        AgentRequest(content="x"),
        AgentResponse(content="y", trace=_trace(confidence=0.5)),
        [],
    )
    assert not low.cache_written


async def test_router_feedback_recorded(tmp_path: object) -> None:
    from pathlib import Path

    path = Path(str(tmp_path)) / "feedback.jsonl"
    store = RouterFeedbackStore(str(path))
    engine = ReflectionEngine(router_feedback_store=store)
    await engine.reflect(
        AgentRequest(content="complex task"),
        AgentResponse(content="done", trace=_trace(tier=Tier.REASONING)),
        [_trace(tier=Tier.SMALL_LLM, confidence=0.3, escalate=True)],
        predicted_tier=Tier.SMALL_LLM,
    )
    entries = store.read_all()
    assert len(entries) == 1
    assert entries[0].predicted_tier == Tier.SMALL_LLM


async def test_promotion_candidate_detection() -> None:
    engine = ReflectionEngine()
    result = await engine.reflect(
        AgentRequest(content="run pipeline"),
        AgentResponse(content="done", trace=_trace(confidence=0.9, tools=["echo"])),
        [_trace(confidence=0.9, tools=["echo"])],
    )
    assert result.promotion_candidate


async def test_reflection_non_blocking_does_not_raise() -> None:
    engine = ReflectionEngine()

    async def bad_hook(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("hook failed")

    engine.register_hook(bad_hook)
    await run_reflection_background(
        engine,
        AgentRequest(content="x"),
        AgentResponse(content="y", trace=_trace()),
        [],
    )
