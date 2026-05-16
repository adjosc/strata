"""Tests for shadow mode and traffic replay."""

from __future__ import annotations

import pytest

from strata.contracts import AgentRequest
from strata.eval.fixtures import DeterministicMockLLM
from strata.factory import build_orchestrator
from strata.monitoring.shadow.comparator import OutputComparator
from strata.monitoring.shadow.replay import TrafficReplay
from strata.monitoring.shadow.sampler import ShadowSampler
from strata.monitoring.shadow.shadow_runner import ShadowRunner
from strata.training.distillation.formatter import TrainingFormatter


@pytest.mark.asyncio
async def test_shadow_does_not_change_production_response() -> None:
    prod = build_orchestrator(client=DeterministicMockLLM())
    shadow_orch = build_orchestrator(client=DeterministicMockLLM())
    runner = ShadowRunner(prod, shadow_orch, sampler=ShadowSampler(fraction=1.0))
    runner.start()
    request = AgentRequest(
        content="Analyze this large dataset and produce a comprehensive report with charts and detailed statistical findings across revenue, churn, and retention metrics for executive review.",
    )
    direct = await prod.handle(request)
    wrapped = await runner.handle(request)
    assert wrapped.content == direct.content


@pytest.mark.asyncio
async def test_shadow_failure_isolated() -> None:
    class FailingOrchestrator:
        async def handle(self, request: AgentRequest) -> None:
            raise RuntimeError("shadow failed")

    prod = build_orchestrator(client=DeterministicMockLLM())
    runner = ShadowRunner(prod, FailingOrchestrator(), sampler=ShadowSampler(fraction=1.0))  # type: ignore[arg-type]
    runner.start()
    response = await runner.handle(AgentRequest(content="Hello!"))
    assert response.content


@pytest.mark.asyncio
async def test_comparator_semantic_similarity() -> None:
    comparator = OutputComparator()
    report = await comparator.compare(
        trace_id="t1",
        prod={"content": "hello world", "tier_used": "PLAYBOOK", "cost_dollars": 0.01, "latency_ms": 10, "tools_called": []},
        shadow={"content": "hello world", "tier_used": "PLAYBOOK", "cost_dollars": 0.01, "latency_ms": 12, "tools_called": []},
    )
    assert report.semantic_similarity > 0.85


def test_replay_strips_dates() -> None:
    text = "Meeting on 2026-05-16 today"
    assert "[DATE]" in TrafficReplay.strip_time_sensitive(text)


def test_sampler_random_fraction() -> None:
    sampler = ShadowSampler(strategy="random_fraction", fraction=0.0, seed=1)
    req = AgentRequest(content="test", trace_id="abc")
    assert not sampler.should_shadow(req)
    sampler_high = ShadowSampler(strategy="random_fraction", fraction=1.0, seed=1)
    assert sampler_high.should_shadow(req)


def test_pii_redacted_before_storage() -> None:
    formatter = TrainingFormatter()
    redacted = formatter.redact_pii("Email user@example.com")
    assert "user@example.com" not in redacted
