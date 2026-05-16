"""Tests for cost/SLO monitoring."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from strata.config import StrataConfig
from strata.contracts import AgentRequest
from strata.eval.fixtures import DeterministicMockLLM
from strata.factory import build_orchestrator
from strata.monitoring.cost_slo.anomalies import AnomalyDetector
from strata.monitoring.cost_slo.budgets import BudgetTracker
from strata.monitoring.cost_slo.forecasting import CostForecaster
from strata.monitoring.cost_slo.slo import SLOTracker


def test_budget_hard_limit_blocks(tmp_path) -> None:
    tracker = BudgetTracker(
        state_path=str(tmp_path / "state.json"),
        audit_path=str(tmp_path / "audit.jsonl"),
        defaults={"daily_per_user": 0.01},
        hard_limit_pct=1.0,
    )
    tracker.record_spend(user_id="u1", tenant_id=None, amount=0.02)
    result = tracker.check(user_id="u1", tenant_id=None)
    assert not result.allowed
    assert result.hard_exceeded


def test_soft_limit_allows_with_flag(tmp_path) -> None:
    tracker = BudgetTracker(
        state_path=str(tmp_path / "state.json"),
        audit_path=str(tmp_path / "audit.jsonl"),
        defaults={"daily_per_user": 1.0},
        soft_limit_pct=0.5,
        hard_limit_pct=1.0,
    )
    tracker.record_spend(user_id="u1", tenant_id=None, amount=0.6)
    result = tracker.check(user_id="u1", tenant_id=None)
    assert result.allowed
    assert result.soft_exceeded


def test_budget_window_reset(tmp_path) -> None:
    from strata.monitoring.cost_slo.budgets import BudgetState

    tracker = BudgetTracker(
        state_path=str(tmp_path / "state.json"),
        audit_path=str(tmp_path / "audit.jsonl"),
        defaults={"daily_per_user": 1.0},
    )
    state = tracker._state.setdefault("user:u1", BudgetState(key="user:u1"))
    state.spent = 0.9
    state.window_start = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    tracker._maybe_reset(state, "daily")
    assert state.spent == 0.0


def test_slo_manual_computation(tmp_path) -> None:
    slo = SLOTracker(samples_path=str(tmp_path / "slo_samples.jsonl"))
    for latency in [100, 200, 300, 400, 5000]:
        slo.record_sample({"latency_ms": latency, "cost_dollars": 0.01, "error": latency > 3000})
    statuses = slo.evaluate("30d")
    p50 = next(s for s in statuses if s.name == "p50_latency")
    assert p50.samples == 5


def test_burn_rate_alerts() -> None:
    from strata.monitoring.cost_slo.slo import SLODefinition

    slo = SLOTracker(
        slos=[
            SLODefinition(name="test", metric="latency_ms_p95", target=1, objective=0.99),
        ],
    )
    for _ in range(20):
        slo.record_sample({"latency_ms": 5000, "cost_dollars": 1.0, "error": True})
    alerts = slo.burn_rate_alerts(threshold=0.0)
    assert alerts


def test_anomaly_detector_flags_spike() -> None:
    series = [1.0] * 50 + [100.0] * 5
    anomalies = AnomalyDetector(method="zscore", sensitivity=2.0, min_data_points=10).detect("cost", series)
    assert anomalies


def test_forecaster_known_trajectory() -> None:
    now = datetime.now(UTC)
    samples = [
        {"timestamp": (now - timedelta(days=i)).isoformat(), "cost_dollars": 10.0}
        for i in range(7)
    ]
    forecast = CostForecaster(monthly_budget=5000.0).forecast(samples)
    assert forecast.daily_rate > 0
    assert forecast.monthly_projection > 0


@pytest.mark.asyncio
async def test_orchestrator_budget_block(tmp_path) -> None:
    cfg = StrataConfig(
        monitoring_budgets_enabled=True,
        budget_daily_per_user=0.001,
        trace_store_path=str(tmp_path / "traces.jsonl"),
    )
    orchestrator = build_orchestrator(config=cfg, client=DeterministicMockLLM())
    orchestrator._budget_tracker.record_spend(user_id="block-user", tenant_id=None, amount=0.01)  # type: ignore[union-attr]
    response = await orchestrator.handle(
        AgentRequest(content="Hello!", user_id="block-user"),
    )
    assert "Budget" in response.content
