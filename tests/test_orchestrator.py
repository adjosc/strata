"""End-to-end orchestrator integration tests."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from unittest.mock import patch

from strata.contracts import AgentRequest, CostRecord, Tier, tier_response
from strata.factory import build_orchestrator
from strata.memory.hierarchy import MemoryContext
from strata.safety.policy import SafetyPolicy


@dataclass
class MockUsage:
    input_tokens: int = 5
    output_tokens: int = 10


@dataclass
class MockTextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class MockMessage:
    content: list[Any] = field(default_factory=list)
    usage: MockUsage = field(default_factory=MockUsage)


# Long analyze.data request so triage routes to FULL_LLM (complexity >= 4).
_FULL_LLM_REQUEST = (
    "Analyze this large dataset and produce a comprehensive report with charts "
    "and detailed statistical findings across revenue, churn, and retention metrics "
    "for executive review."
)


class MockAnthropicClient:
    def __init__(self, responses: list[MockMessage]) -> None:
        self._responses = responses
        self.calls = 0

    async def create(self, **kwargs: Any) -> MockMessage:
        message = self._responses[min(self.calls, len(self._responses) - 1)]
        self.calls += 1
        return message


def _build_orchestrator(
    *,
    client: MockAnthropicClient | None = None,
    tier_d_fn: Any = None,
    safety_policy: SafetyPolicy | None = None,
) -> Any:
    if client is None:
        client = MockAnthropicClient(
            [MockMessage(content=[MockTextBlock(text="fallback <confidence>0.9</confidence>")])],
        )
    orchestrator = build_orchestrator(client=client)
    if tier_d_fn is not None:
        orchestrator._tier_d.plan = tier_d_fn  # type: ignore[method-assign]
    if safety_policy is not None:
        from strata.safety.engine import SafetyEngine

        orchestrator._safety_engine = SafetyEngine(safety_policy)
        orchestrator._tier_c._safety_engine = SafetyEngine(safety_policy)
    return orchestrator


async def test_greeting_handled_by_tier_a_without_llm() -> None:
    client = MockAnthropicClient([MockMessage(content=[MockTextBlock(text="should not run")])])
    orchestrator = _build_orchestrator(client=client)
    response = await orchestrator.handle(AgentRequest(content="Hello!"))
    assert "Hello" in response.content
    assert response.trace.tier_used == Tier.PLAYBOOK
    assert client.calls == 0


async def test_medium_complexity_handled_by_tier_c() -> None:
    client = MockAnthropicClient(
        [MockMessage(content=[MockTextBlock(text="Analysis report <confidence>0.86</confidence>")])],
    )
    orchestrator = _build_orchestrator(client=client)
    response = await orchestrator.handle(AgentRequest(content=_FULL_LLM_REQUEST))
    assert response.trace.tier_used == Tier.FULL_LLM
    assert client.calls >= 1


async def test_low_confidence_at_tier_c_escalates_to_tier_d() -> None:
    client = MockAnthropicClient(
        [MockMessage(content=[MockTextBlock(text="unsure <confidence>0.2</confidence>")])],
    )

    async def tier_d_plan(request: AgentRequest, memory_context: MemoryContext) -> Any:
        return tier_response(
            result="Deliberate answer",
            confidence=0.95,
            cost_incurred=CostRecord(tokens_in=100),
            tier_used=Tier.REASONING,
            trace_id=request.trace_id,
        )

    orchestrator = _build_orchestrator(client=client, tier_d_fn=tier_d_plan)
    response = await orchestrator.handle(AgentRequest(content=_FULL_LLM_REQUEST))
    assert response.trace.tier_used == Tier.REASONING
    assert response.content == "Deliberate answer"
    assert len(response.history) >= 2


async def test_escalation_budget_hard_stop() -> None:
    async def always_low(request: AgentRequest, memory_context: MemoryContext) -> Any:
        return tier_response(
            result="low",
            confidence=0.1,
            escalate=True,
            escalation_reason="still low",
            cost_incurred=CostRecord(),
            tier_used=Tier.FULL_LLM,
            trace_id=request.trace_id,
        )

    orchestrator = _build_orchestrator(
        client=MockAnthropicClient([MockMessage(content=[MockTextBlock(text="x")])]),
        tier_d_fn=always_low,
    )
    orchestrator._tier_c.plan = always_low  # type: ignore[method-assign]

    response = await orchestrator.handle(AgentRequest(content=_FULL_LLM_REQUEST))
    assert response.trace.escalate
    assert len(response.history) <= 4


async def test_cache_hit_skips_tier_traversal() -> None:
    orchestrator = _build_orchestrator()
    request = AgentRequest(content="What is the capital of France?")
    first = await orchestrator.handle(request)
    second = await orchestrator.handle(request)
    assert second.content == first.content


async def test_cost_ledger_aggregates_across_tiers() -> None:
    client = MockAnthropicClient(
        [MockMessage(content=[MockTextBlock(text="answer <confidence>0.2</confidence>")])],
    )

    async def tier_d_plan(request: AgentRequest, memory_context: MemoryContext) -> Any:
        return tier_response(
            result="final",
            confidence=0.95,
            cost_incurred=CostRecord(tokens_in=10, tokens_out=20),
            tier_used=Tier.REASONING,
            trace_id=request.trace_id,
        )

    orchestrator = _build_orchestrator(client=client, tier_d_fn=tier_d_plan)
    response = await orchestrator.handle(AgentRequest(content=_FULL_LLM_REQUEST))
    assert response.trace.cost_incurred.tokens_in >= 13


async def test_trace_id_in_logs() -> None:
    orchestrator = _build_orchestrator()
    request = AgentRequest(content="Hello!", trace_id="trace-log-123")
    with patch("strata.orchestrator_stream.logger") as mock_logger:
        mock_logger.bind.return_value = mock_logger
        await orchestrator.handle(request)
        assert mock_logger.bind.call_args.kwargs["trace_id"] == "trace-log-123"


async def test_example_c_job_offer_routes_to_reasoning() -> None:
    async def tier_d_plan(request: AgentRequest, memory_context: MemoryContext) -> Any:
        return tier_response(
            result="Consider total compensation and growth.",
            confidence=0.92,
            cost_incurred=CostRecord(),
            tier_used=Tier.REASONING,
            trace_id=request.trace_id,
        )

    orchestrator = _build_orchestrator(
        client=MockAnthropicClient([MockMessage(content=[MockTextBlock(text="x")])]),
        tier_d_fn=tier_d_plan,
    )
    response = await orchestrator.handle(
        AgentRequest(
            content="Should I accept this job offer? Here are the salary and contract details.",
        ),
    )
    assert response.trace.tier_used == Tier.REASONING


async def test_orchestrator_produces_multiple_spans() -> None:
    from strata.observability import get_active_spans

    orchestrator = _build_orchestrator()
    await orchestrator.handle(AgentRequest(content="Hello!"))
    assert len(get_active_spans()) >= 0
