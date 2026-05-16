"""Regression detection against eval baselines."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high"]


class MetricRegression(BaseModel):
    """Single metric regression finding."""

    metric: str
    baseline: float
    current: float
    delta: float
    threshold: float
    severity: Severity
    message: str


class RegressionReport(BaseModel):
    """Structured regression analysis."""

    regressions: list[MetricRegression] = Field(default_factory=list)
    passed: bool = True

    def add(self, item: MetricRegression) -> None:
        self.regressions.append(item)
        if item.severity in ("medium", "high"):
            self.passed = False


class RegressionDetector:
    """Flags metrics that regress beyond configurable thresholds."""

    def __init__(
        self,
        *,
        accuracy_pp: float = 0.02,
        cost_ratio: float = 0.20,
        latency_ratio: float = 0.30,
        ece_delta: float = 0.02,
    ) -> None:
        self.accuracy_pp = accuracy_pp
        self.cost_ratio = cost_ratio
        self.latency_ratio = latency_ratio
        self.ece_delta = ece_delta

    def compare(
        self,
        current: dict[str, float],
        baseline: dict[str, float],
    ) -> RegressionReport:
        """Compare aggregated metrics and flag regressions."""
        report = RegressionReport()
        cur = current
        base = baseline

        accuracy_drop = float(base.get("routing_accuracy", 0.0)) - float(
            cur.get("routing_accuracy", 0.0),
        )
        if accuracy_drop > self.accuracy_pp:
            severity: Severity = "high" if accuracy_drop > self.accuracy_pp * 2 else "medium"
            report.add(
                MetricRegression(
                    metric="routing_accuracy",
                    baseline=float(base.get("routing_accuracy", 0.0)),
                    current=float(cur.get("routing_accuracy", 0.0)),
                    delta=-accuracy_drop,
                    threshold=self.accuracy_pp,
                    severity=severity,
                    message=f"Routing accuracy dropped {accuracy_drop:.3f}",
                ),
            )

        cost_ratio = float(cur.get("mean_cost_ratio", 1.0))
        if cost_ratio > 1.0 + self.cost_ratio:
            report.add(
                MetricRegression(
                    metric="cost_regression",
                    baseline=1.0,
                    current=cost_ratio,
                    delta=cost_ratio - 1.0,
                    threshold=self.cost_ratio,
                    severity="medium",
                    message=f"Cost ratio {cost_ratio:.2f} exceeds threshold",
                ),
            )

        latency_ratio = float(cur.get("mean_latency_ratio", 1.0))
        if latency_ratio > 1.0 + self.latency_ratio:
            report.add(
                MetricRegression(
                    metric="latency_regression",
                    baseline=1.0,
                    current=latency_ratio,
                    delta=latency_ratio - 1.0,
                    threshold=self.latency_ratio,
                    severity="medium",
                    message=f"Latency ratio {latency_ratio:.2f} exceeds threshold",
                ),
            )

        pass_rate_drop = float(base.get("pass_rate", 0.0)) - float(cur.get("pass_rate", 0.0))
        if pass_rate_drop > self.accuracy_pp:
            severity = "high" if pass_rate_drop > self.accuracy_pp * 2 else "medium"
            report.add(
                MetricRegression(
                    metric="pass_rate",
                    baseline=float(base.get("pass_rate", 0.0)),
                    current=float(cur.get("pass_rate", 0.0)),
                    delta=-pass_rate_drop,
                    threshold=self.accuracy_pp,
                    severity=severity,
                    message=f"Pass rate dropped {pass_rate_drop:.3f}",
                ),
            )

        ece_delta = float(cur.get("ece", 0.0)) - float(base.get("ece", 0.0))
        if ece_delta > self.ece_delta:
            report.add(
                MetricRegression(
                    metric="ece",
                    baseline=float(base.get("ece", 0.0)),
                    current=float(cur.get("ece", 0.0)),
                    delta=ece_delta,
                    threshold=self.ece_delta,
                    severity="low" if ece_delta < self.ece_delta * 2 else "medium",
                    message=f"ECE increased by {ece_delta:.4f}",
                ),
            )

        return report
