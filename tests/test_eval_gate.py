"""Eval regression gate tests (Prompt 39)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from strata.eval.harness import EvalHarness
from strata.eval.regression import RegressionDetector


def test_regression_fails_on_lower_routing_accuracy() -> None:
    detector = RegressionDetector(accuracy_pp=0.02)
    report = detector.compare(
        {"routing_accuracy": 0.50, "pass_rate": 0.5, "ece": 0.1},
        {"routing_accuracy": 0.60, "pass_rate": 0.5, "ece": 0.1},
    )
    assert not report.passed
    assert any(r.metric == "routing_accuracy" for r in report.regressions)


def test_regression_fails_on_lower_pass_rate() -> None:
    detector = RegressionDetector(accuracy_pp=0.02)
    report = detector.compare(
        {"routing_accuracy": 0.60, "pass_rate": 0.40, "ece": 0.1},
        {"routing_accuracy": 0.60, "pass_rate": 0.55, "ece": 0.1},
    )
    assert not report.passed
    assert any(r.metric == "pass_rate" for r in report.regressions)


def test_regression_fails_on_higher_ece() -> None:
    detector = RegressionDetector(ece_delta=0.03)
    report = detector.compare(
        {"routing_accuracy": 0.60, "pass_rate": 0.55, "ece": 0.20},
        {"routing_accuracy": 0.60, "pass_rate": 0.55, "ece": 0.10},
    )
    assert not report.passed
    assert any(r.metric == "ece" for r in report.regressions)


def test_regression_passes_within_threshold() -> None:
    detector = RegressionDetector()
    report = detector.compare(
        {"routing_accuracy": 0.59, "pass_rate": 0.54, "ece": 0.12},
        {"routing_accuracy": 0.60, "pass_rate": 0.55, "ece": 0.10},
    )
    assert report.passed


def test_gate_cli_missing_baseline(tmp_path: Path) -> None:
    from strata.eval.cli import main

    with pytest.raises(SystemExit) as exc:
        main(["gate", "--dataset", "eval-data/golden", "--baseline", str(tmp_path / "missing.json")])
    assert exc.value.code == 2


def test_malformed_baseline_rejected(tmp_path: Path) -> None:

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        EvalHarness.load_report(bad)
