"""Drift alert generation."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from strata.monitoring.drift.detectors import DriftReport, Severity


class DriftAlert(BaseModel):
    """Structured drift alert."""

    title: str
    severity: Severity
    detector: str
    metric_value: float
    threshold: float
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


def alerts_from_reports(reports: list[DriftReport]) -> list[DriftAlert]:
    """Convert drift reports to alerts for high/medium severity."""
    alerts: list[DriftAlert] = []
    for report in reports:
        if not report.drift_detected:
            continue
        if report.severity == "low":
            continue
        alerts.append(
            DriftAlert(
                title=f"Drift detected: {report.detector}",
                severity=report.severity,
                detector=report.detector,
                metric_value=report.metric_value,
                threshold=report.threshold,
                message=(
                    f"{report.detector} drift {report.metric_value:.3f} "
                    f"exceeds threshold {report.threshold:.3f}"
                ),
                details=report.details,
            ),
        )
    return alerts
