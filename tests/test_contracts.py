"""Tests for core STRATA data contracts."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from strata.contracts import (
    AgentRequest,
    AgentResponse,
    CostRecord,
    RequestContext,
    RoutingDecision,
    SafetyFlag,
    Tier,
    TierResponse,
)


def test_cost_record_addition_is_commutative() -> None:
    a = CostRecord(tokens_in=10, tokens_out=5, latency_ms=1.0, dollars=0.01)
    b = CostRecord(tokens_in=20, tokens_out=15, latency_ms=2.0, dollars=0.02)
    assert a + b == b + a


def test_cost_record_addition_is_associative() -> None:
    a = CostRecord(tokens_in=1, tokens_out=2)
    b = CostRecord(tokens_in=3, tokens_out=4)
    c = CostRecord(tokens_in=5, tokens_out=6)
    assert (a + b) + c == a + (b + c)


def test_cost_record_sum_with_zero() -> None:
    records = [CostRecord(tokens_in=1), CostRecord(tokens_in=2)]
    assert sum(records) == CostRecord(tokens_in=3)


def test_tier_response_rejects_confidence_outside_range() -> None:
    with pytest.raises(ValidationError):
        TierResponse(
            result="ok",
            confidence=1.5,
            cost_incurred=CostRecord(),
            tier_used=Tier.PLAYBOOK,
            trace_id="trace-1",
        )


def test_agent_request_auto_generates_trace_id() -> None:
    first = AgentRequest(content="hello")
    second = AgentRequest(content="hello")
    assert first.trace_id
    assert second.trace_id
    assert first.trace_id != second.trace_id


def test_tier_ordering_comparisons() -> None:
    assert Tier.PLAYBOOK < Tier.SMALL_LLM < Tier.FULL_LLM < Tier.REASONING
    assert Tier.INGRESS < Tier.TRIAGE < Tier.PLAYBOOK


def test_routing_decision_validates_complexity_and_novelty() -> None:
    with pytest.raises(ValidationError):
        RoutingDecision(
            target_tier=Tier.PLAYBOOK,
            intent="qa.factual",
            complexity=6,
            risk="low",
            novelty=0.5,
            rationale="invalid complexity",
        )
    with pytest.raises(ValidationError):
        RoutingDecision(
            target_tier=Tier.PLAYBOOK,
            intent="qa.factual",
            complexity=3,
            risk="low",
            novelty=1.5,
            rationale="invalid novelty",
        )


def test_cost_record_not_implemented_for_wrong_types() -> None:
    record = CostRecord(tokens_in=1)
    assert record.__add__("nope") is NotImplemented
    assert record.__radd__(1) is NotImplemented


def test_tier_response_accepts_valid_confidence() -> None:
    response = TierResponse(
        result="ok",
        confidence=0.5,
        cost_incurred=CostRecord(),
        tier_used=Tier.PLAYBOOK,
        trace_id="trace-1",
    )
    assert response.confidence == 0.5


def test_request_context_from_request() -> None:
    request = AgentRequest(content="hi", user_id="u1", session_id="s1", metadata={"k": "v"})
    context = RequestContext.from_request(request)
    assert context.trace_id == request.trace_id
    assert context.user_id == "u1"
    assert context.metadata == {"k": "v"}


def test_agent_response_and_safety_flag_models() -> None:
    trace = TierResponse[Any](
        result="answer",
        confidence=1.0,
        cost_incurred=CostRecord(),
        tier_used=Tier.FULL_LLM,
        trace_id="t",
    )
    response = AgentResponse(content="answer", trace=trace, history=[trace])
    flag = SafetyFlag(rule_name="r", severity="info", message="m")
    assert response.history[0].result == "answer"
    assert flag.severity == "info"
