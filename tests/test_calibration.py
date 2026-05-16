"""Tests for calibration training."""

from __future__ import annotations

import pytest

from strata.eval.metrics import ece
from strata.training.calibration import (
    CalibrationMethod,
    Calibrator,
    ReliabilityDiagram,
    calibration_report,
    run_calibration_check,
)

pytest.importorskip("sklearn")


def test_platt_improves_ece_on_miscalibrated_data() -> None:
    raw_scores = [0.9] * 50 + [0.1] * 50
    labels = [0.0] * 50 + [1.0] * 50
    before = ece(raw_scores, labels)
    calibrator = Calibrator(CalibrationMethod.PLATT)
    calibrator.fit(raw_scores, labels)
    calibrated = calibrator.transform(raw_scores)
    after = ece(calibrated, labels)
    assert after < before


def test_temperature_preserves_ranking() -> None:
    raw = [-2.0, 0.0, 2.0]
    calibrator = Calibrator(CalibrationMethod.TEMPERATURE)
    calibrator.fit(raw, [0, 1, 1])
    transformed = calibrator.transform(raw)
    assert raw.index(max(raw)) == transformed.index(max(transformed))


def test_reliability_diagram_bins() -> None:
    diagram = ReliabilityDiagram.compute([0.1, 0.2, 0.8, 0.9], [0, 0, 1, 1], n_bins=2)
    assert len(diagram.bin_counts) == 2


def test_calibration_report_fields() -> None:
    report = calibration_report([0.2, 0.8], [0, 1], method=CalibrationMethod.NONE)
    assert report.ece >= 0.0
    assert report.brier_score >= 0.0


def test_calibration_check_pass(tmp_path) -> None:
    path = tmp_path / "traffic.jsonl"
    lines = []
    for conf, correct in zip([0.2, 0.8], [0, 1], strict=True):
        lines.append(f'{{"confidence": {conf}, "correct": {correct}}}')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert run_calibration_check("models/triage/v1/intent", str(path), ece_threshold=0.5)


def test_calibrator_save_load(tmp_path) -> None:
    calibrator = Calibrator(CalibrationMethod.PLATT)
    calibrator.fit([0.1, 0.9], [0, 1])
    target = tmp_path / "calibrator.json"
    calibrator.save(target)
    loaded = Calibrator()
    loaded.load(target)
    assert loaded.method == CalibrationMethod.PLATT
