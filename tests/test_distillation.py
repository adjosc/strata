"""Tests for distillation pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from strata.training.distillation.collector import TraceCollector
from strata.training.distillation.deploy import CanaryDeployer
from strata.training.distillation.evaluator import DistillationEvaluator
from strata.training.distillation.formatter import TrainingFormatter


def test_collector_filters_traces(tmp_path: Path) -> None:
    trace_dir = tmp_path / "traces"
    trace_dir.mkdir()
    good = {
        "tier": "FULL_LLM",
        "confidence": 0.9,
        "outcome": "success",
        "safety_vetoes": 0,
        "input": "analyze sales",
        "response": "report " * 10,
    }
    bad = {"tier": "SMALL_LLM", "confidence": 0.9, "input": "hi", "response": "x"}
    (trace_dir / "t.jsonl").write_text(json.dumps(good) + "\n" + json.dumps(bad) + "\n", encoding="utf-8")
    collector = TraceCollector()
    traces = collector.collect_sync(trace_dir)
    assert len(traces) == 1


def test_formatter_strips_pii() -> None:
    formatter = TrainingFormatter()
    redacted = formatter.redact_pii("Contact me at user@example.com or 123-45-6789")
    assert "[REDACTED]" in redacted
    assert "user@example.com" not in redacted


def test_formatter_rejects_short_responses() -> None:
    from strata.training.distillation.collector import TeacherTrace

    formatter = TrainingFormatter(min_response_length=50)
    trace = TeacherTrace(input_text="q", plan="", response="short", metadata={})
    assert formatter.format_trace(trace) is None


def test_canary_rollback_on_regression() -> None:
    deployer = CanaryDeployer()
    control = {"quality": 0.9, "latency_p99": 100.0, "cost": 0.01}
    candidate = {"quality": 0.5, "latency_p99": 100.0, "cost": 0.01, "safety_failures": 0}
    assert deployer.check_rollback(control, candidate)


@pytest.mark.asyncio
async def test_evaluator_gates(tmp_path: Path) -> None:
    from strata.eval.fixtures import DeterministicMockLLM
    from strata.eval.harness import EvalHarness
    from strata.factory import build_orchestrator

    orchestrator = build_orchestrator(client=DeterministicMockLLM())
    harness = EvalHarness(orchestrator, "eval-data/golden") if Path("eval-data/golden").exists() else None
    if harness is None:
        pytest.skip("golden dataset missing")
    baseline = await harness.run()
    evaluator = DistillationEvaluator(harness)
    report = await evaluator.evaluate(baseline, baseline)
    assert report.passed
