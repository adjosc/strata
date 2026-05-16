"""Tests for quality regression monitoring."""

from __future__ import annotations

import asyncio

import pytest

from strata.monitoring.quality.alerts import AlertRouter, MockAlertChannel
from strata.monitoring.quality.continuous_eval import ContinuousEval
from strata.monitoring.quality.detectors import QualityRegressionDetector
from strata.monitoring.quality.user_feedback import FeedbackEvent, UserFeedbackTracker


@pytest.mark.asyncio
async def test_continuous_eval_against_baseline(tmp_path) -> None:
    from pathlib import Path

    if not Path("eval-data/golden").exists():
        pytest.skip("golden dataset missing")
    evaluator = ContinuousEval(
        dataset="eval-data/golden",
        results_dir=str(tmp_path / "quality_eval"),
    )
    first = await evaluator.run()
    second = await evaluator.run()
    assert first.report["example_count"] == second.report["example_count"]


def test_feedback_tracker_aggregate(tmp_path) -> None:
    tracker = UserFeedbackTracker(str(tmp_path / "feedback.jsonl"))
    tracker.record(FeedbackEvent(trace_id="1", kind="thumbs_up", tier="PLAYBOOK"))
    tracker.record(FeedbackEvent(trace_id="2", kind="thumbs_down", tier="PLAYBOOK"))
    agg = tracker.aggregate(tier="PLAYBOOK")
    assert agg["positive_rate"] == 0.5


def test_accuracy_drop_triggers_alert() -> None:
    detector = QualityRegressionDetector(accuracy_drop_pp=0.02)
    alerts = detector.evaluate(
        {"routing_accuracy": 0.80},
        {"routing_accuracy": 0.90},
    )
    assert any(a.alert_type == "accuracy_drop" for a in alerts)


def test_alert_dedup_within_window() -> None:
    channel = MockAlertChannel()
    router = AlertRouter(
        channels_by_severity={"high": [channel]},
        dedup_window_seconds=300,
    )
    from strata.monitoring.quality.detectors import RegressionAlert

    alert = RegressionAlert(
        alert_type="accuracy_drop",
        severity="high",
        message="test",
        current=0.8,
        baseline=0.9,
        threshold=0.02,
    )

    async def run() -> None:
        await router.route([alert, alert])

    asyncio.run(run())
    assert len(channel.sent) == 1


@pytest.mark.asyncio
async def test_auto_rollback_on_critical() -> None:
    from strata.monitoring.quality.detectors import RegressionAlert

    router = AlertRouter()
    alerts = [
        RegressionAlert(
            alert_type="accuracy_drop",
            severity="critical",
            message="deploy regression",
            current=0.5,
            baseline=0.9,
            threshold=0.02,
        ),
    ]
    rolled = await router.maybe_trigger_rollback(alerts, auto_rollback=True)
    assert rolled
