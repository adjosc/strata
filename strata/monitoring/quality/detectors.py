"""Quality regression detectors."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from strata.monitoring.quality.user_feedback import UserFeedbackTracker

Severity = Literal["low", "medium", "high", "critical"]


class RegressionAlert(BaseModel):
    """Structured quality regression alert."""

    alert_type: str
    severity: Severity
    message: str
    current: float
    baseline: float
    threshold: float
    details: dict[str, Any] = Field(default_factory=dict)


class QualityRegressionDetector:
    """Detect quality regressions from eval and feedback metrics."""

    def __init__(
        self,
        *,
        accuracy_drop_pp: float = 0.02,
        feedback_drop_pp: float = 0.05,
        safety_veto_spike: float = 1.5,
        ece_increase: float = 0.03,
        error_rate_spike: float = 3.0,
    ) -> None:
        self.accuracy_drop_pp = accuracy_drop_pp
        self.feedback_drop_pp = feedback_drop_pp
        self.safety_veto_spike = safety_veto_spike
        self.ece_increase = ece_increase
        self.error_rate_spike = error_rate_spike

    def evaluate(
        self,
        current: dict[str, float],
        baseline: dict[str, float],
        *,
        feedback_tracker: UserFeedbackTracker | None = None,
    ) -> list[RegressionAlert]:
        alerts: list[RegressionAlert] = []
        cur_acc = float(current.get("routing_accuracy", 0.0))
        base_acc = float(baseline.get("routing_accuracy", cur_acc))
        if base_acc - cur_acc > self.accuracy_drop_pp:
            alerts.append(
                RegressionAlert(
                    alert_type="accuracy_drop",
                    severity="high",
                    message=f"Routing accuracy dropped {base_acc - cur_acc:.3f}",
                    current=cur_acc,
                    baseline=base_acc,
                    threshold=self.accuracy_drop_pp,
                ),
            )

        cur_ece = float(current.get("ece", 0.0))
        base_ece = float(baseline.get("ece", 0.0))
        if cur_ece - base_ece > self.ece_increase:
            alerts.append(
                RegressionAlert(
                    alert_type="ece_worsened",
                    severity="medium",
                    message=f"ECE increased by {cur_ece - base_ece:.4f}",
                    current=cur_ece,
                    baseline=base_ece,
                    threshold=self.ece_increase,
                ),
            )

        cur_pass = float(current.get("pass_rate", 1.0))
        base_pass = float(baseline.get("pass_rate", 1.0))
        error_cur = 1.0 - cur_pass
        error_base = max(1e-6, 1.0 - base_pass)
        if error_cur > error_base * self.error_rate_spike:
            alerts.append(
                RegressionAlert(
                    alert_type="error_rate_spike",
                    severity="critical",
                    message="Error rate spiked vs baseline",
                    current=error_cur,
                    baseline=error_base,
                    threshold=self.error_rate_spike,
                ),
            )

        if feedback_tracker is not None:
            current_fb = feedback_tracker.aggregate()
            # Baseline feedback rate stored externally; use 0.8 default baseline
            base_rate = float(baseline.get("feedback_positive_rate", 0.8))
            if base_rate - current_fb["positive_rate"] > self.feedback_drop_pp:
                alerts.append(
                    RegressionAlert(
                        alert_type="feedback_drop",
                        severity="high",
                        message="Positive feedback rate dropped",
                        current=current_fb["positive_rate"],
                        baseline=base_rate,
                        threshold=self.feedback_drop_pp,
                    ),
                )

        cur_veto = float(current.get("safety_veto_rate", 0.0))
        base_veto = float(baseline.get("safety_veto_rate", 0.0))
        if base_veto > 0 and cur_veto > base_veto * self.safety_veto_spike:
            alerts.append(
                RegressionAlert(
                    alert_type="safety_veto_spike",
                    severity="critical",
                    message="Safety veto rate spiked",
                    current=cur_veto,
                    baseline=base_veto,
                    threshold=self.safety_veto_spike,
                ),
            )
        return alerts
