"""Tests for drift detection."""

from __future__ import annotations

import random

from strata.monitoring.drift.baselines import BaselineManager
from strata.monitoring.drift.detectors import (
    DriftMonitoringService,
    InputDriftDetector,
    extract_features,
)
from strata.monitoring.drift.statistics import (
    kolmogorov_smirnov,
    population_stability_index,
)
from strata.monitoring.trace_store import TraceStore


def test_ks_detects_different_distributions() -> None:
    ref = [float(i) for i in range(100)]
    cur = [float(i + 50) for i in range(100)]
    stat, p_value = kolmogorov_smirnov(ref, cur)
    assert stat > 0.3
    assert p_value < 0.5


def test_psi_high_on_shift() -> None:
    ref = [1.0] * 100 + [2.0] * 100
    cur = [5.0] * 200
    psi = population_stability_index(ref, cur)
    assert psi > 0.2


def test_psi_low_on_identical_resample() -> None:
    ref = [random.gauss(0, 1) for _ in range(500)]
    cur = list(ref)
    psi = population_stability_index(ref, cur)
    assert psi < 0.1


def test_input_drift_detector_flags_shift() -> None:
    baseline = extract_features(
        [{"input": "hi", "intent": "meta.system", "tier_used": "PLAYBOOK", "cost_dollars": 0.001, "latency_ms": 10.0} for _ in range(50)],
    )
    current = extract_features(
        [{"input": "x" * 400, "intent": "analyze.data", "tier_used": "FULL_LLM", "cost_dollars": 1.0, "latency_ms": 8000.0} for _ in range(50)],
    )
    detector = InputDriftDetector(threshold=0.2)
    detector.fit_baseline(baseline)
    report = detector.check(current)
    assert report.drift_detected


def test_baseline_manager_missing_graceful() -> None:
    mgr = BaselineManager()
    assert mgr.get_baseline("7d", "nonexistent") is None


def test_trace_store_window_excludes_old(tmp_path) -> None:
    from datetime import UTC, datetime, timedelta

    store = TraceStore(str(tmp_path / "traces.jsonl"))
    old = datetime.now(UTC) - timedelta(hours=5)
    store.append({"trace_id": "old", "timestamp": old.isoformat(), "input": "a"})
    store.append({"trace_id": "new", "timestamp": datetime.now(UTC).isoformat(), "input": "b"})
    rows = store.query_window(window=timedelta(hours=1))
    assert len(rows) == 1
    assert rows[0]["trace_id"] == "new"


def test_drift_stress_triggers_high_severity() -> None:
    service = DriftMonitoringService(psi_threshold=0.2)
    baseline = [{"input": "a", "intent": "qa.factual", "tier_used": "PLAYBOOK", "cost_dollars": 0.01, "latency_ms": 20.0} for _ in range(80)]
    shifted = [{"input": "b" * 300, "intent": "analyze.data", "tier_used": "REASONING", "cost_dollars": 2.0, "latency_ms": 9000.0} for _ in range(80)]
    service.fit_from_traces(baseline)
    reports = service.check_traces(shifted)
    assert any(r.severity == "high" for r in reports)
