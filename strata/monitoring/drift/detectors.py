"""Drift detector implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from typing import Any, Literal

from pydantic import BaseModel, Field

from strata.monitoring.drift import statistics as stats
from strata.monitoring.drift.baselines import BaselineManager, WindowKind

Severity = Literal["low", "medium", "high"]


class DriftReport(BaseModel):
    """Result from a drift check."""

    detector: str
    drift_detected: bool
    severity: Severity = "low"
    metric_value: float = 0.0
    threshold: float = 0.0
    details: dict[str, Any] = Field(default_factory=dict)


class DriftDetector(ABC):
    """Base drift detector."""

    name: str = "base"
    threshold: float = 0.2

    def __init__(self, *, threshold: float = 0.2) -> None:
        self.threshold = threshold
        self._baseline: dict[str, Any] = {}

    def fit_baseline(self, reference_data: dict[str, Any]) -> None:
        self._baseline = dict(reference_data)

    @abstractmethod
    def check(self, current_data: dict[str, Any]) -> DriftReport:
        ...


def _severity_from_psi(psi: float, threshold: float) -> Severity:
    if psi >= threshold * 3:
        return "high"
    if psi >= threshold * 1.5:
        return "medium"
    return "low"


class InputDriftDetector(DriftDetector):
    """Detect drift on input length, intent, complexity, embeddings."""

    name = "input"

    def check(self, current_data: dict[str, Any]) -> DriftReport:
        reports: list[DriftReport] = []
        ref_lengths = self._baseline.get("input_lengths", [])
        cur_lengths = current_data.get("input_lengths", [])
        if ref_lengths and cur_lengths:
            psi = stats.population_stability_index(ref_lengths, cur_lengths)
            reports.append(
                DriftReport(
                    detector="input.length",
                    drift_detected=psi > self.threshold,
                    severity=_severity_from_psi(psi, self.threshold),
                    metric_value=psi,
                    threshold=self.threshold,
                ),
            )
        ref_intents = self._baseline.get("intent_counts", {})
        cur_intents = current_data.get("intent_counts", {})
        if ref_intents and cur_intents:
            keys = sorted(set(ref_intents) | set(cur_intents))
            ref_dist = [float(ref_intents.get(k, 0)) for k in keys]
            cur_dist = [float(cur_intents.get(k, 0)) for k in keys]
            s = sum(ref_dist) or 1.0
            t = sum(cur_dist) or 1.0
            ref_dist = [v / s for v in ref_dist]
            cur_dist = [v / t for v in cur_dist]
            psi = stats.population_stability_index(
                [float(i) for i, v in enumerate(ref_dist) for _ in range(int(v * 100) or 1)],
                [float(i) for i, v in enumerate(cur_dist) for _ in range(int(v * 100) or 1)],
            )
            reports.append(
                DriftReport(
                    detector="input.intent",
                    drift_detected=psi > self.threshold,
                    severity=_severity_from_psi(psi, self.threshold),
                    metric_value=psi,
                    threshold=self.threshold,
                ),
            )
        if not reports:
            return DriftReport(detector=self.name, drift_detected=False)
        worst = max(reports, key=lambda r: r.metric_value)
        return DriftReport(
            detector=self.name,
            drift_detected=any(r.drift_detected for r in reports),
            severity=worst.severity,
            metric_value=worst.metric_value,
            threshold=self.threshold,
            details={"sub_reports": [r.model_dump() for r in reports]},
        )


class OutputDriftDetector(DriftDetector):
    """Detect drift on outputs: length, tier, cost, latency."""

    name = "output"

    def check(self, current_data: dict[str, Any]) -> DriftReport:
        ref_cost = self._baseline.get("costs", [])
        cur_cost = current_data.get("costs", [])
        psi = 0.0
        if ref_cost and cur_cost:
            psi = max(
                psi,
                stats.population_stability_index(ref_cost, cur_cost),
            )
        ref_lat = self._baseline.get("latencies", [])
        cur_lat = current_data.get("latencies", [])
        if ref_lat and cur_lat:
            psi = max(
                psi,
                stats.population_stability_index(ref_lat, cur_lat),
            )
        return DriftReport(
            detector=self.name,
            drift_detected=psi > self.threshold,
            severity=_severity_from_psi(psi, self.threshold),
            metric_value=psi,
            threshold=self.threshold,
        )


class EmbeddingDriftDetector(DriftDetector):
    """PSI on binned embedding projections."""

    name = "embedding"

    def check(self, current_data: dict[str, Any]) -> DriftReport:
        ref_bins = self._baseline.get("embedding_bins", [])
        cur_bins = current_data.get("embedding_bins", [])
        if not ref_bins or not cur_bins:
            return DriftReport(detector=self.name, drift_detected=False)
        psi = stats.population_stability_index(ref_bins, cur_bins)
        return DriftReport(
            detector=self.name,
            drift_detected=psi > self.threshold,
            severity=_severity_from_psi(psi, self.threshold),
            metric_value=psi,
            threshold=self.threshold,
        )


class RouterDriftDetector(DriftDetector):
    """Detect shifts in routing decision distribution."""

    name = "router"

    def check(self, current_data: dict[str, Any]) -> DriftReport:
        ref = self._baseline.get("tier_counts", {})
        cur = current_data.get("tier_counts", {})
        if not ref or not cur:
            return DriftReport(detector=self.name, drift_detected=False)
        keys = sorted(set(ref) | set(cur))
        ref_dist = [float(ref.get(k, 0)) for k in keys]
        cur_dist = [float(cur.get(k, 0)) for k in keys]
        s_ref = sum(ref_dist) or 1.0
        s_cur = sum(cur_dist) or 1.0
        ref_norm = [v / s_ref for v in ref_dist]
        cur_norm = [v / s_cur for v in cur_dist]
        expanded_ref: list[float] = []
        expanded_cur: list[float] = []
        for idx, (rv, cv) in enumerate(zip(ref_norm, cur_norm, strict=True)):
            expanded_ref.extend([float(idx)] * max(1, int(rv * 100)))
            expanded_cur.extend([float(idx)] * max(1, int(cv * 100)))
        psi = stats.population_stability_index(expanded_ref, expanded_cur)
        drift = psi > self.threshold
        return DriftReport(
            detector=self.name,
            drift_detected=drift,
            severity=_severity_from_psi(psi, self.threshold),
            metric_value=psi,
            threshold=self.threshold,
            details={"tier_counts": cur},
        )


def extract_features(traces: list[dict[str, Any]]) -> dict[str, Any]:
    """Build feature dict from trace rows for detectors."""
    lengths: list[float] = []
    costs: list[float] = []
    latencies: list[float] = []
    intent_counts: Counter[str] = Counter()
    tier_counts: Counter[str] = Counter()
    embedding_bins: list[float] = []
    for row in traces:
        text = str(row.get("input", row.get("request_content", "")))
        lengths.append(float(len(text)))
        costs.append(float(row.get("cost_dollars", 0.0)))
        latencies.append(float(row.get("latency_ms", 0.0)))
        intent_counts[str(row.get("intent", "unknown"))] += 1
        tier_counts[str(row.get("tier_used", row.get("predicted_tier", "unknown")))] += 1
        emb = row.get("embedding_projection")
        if emb is not None:
            embedding_bins.append(float(emb))
        else:
            embedding_bins.append(float(len(text) % 128))
    return {
        "input_lengths": lengths,
        "intent_counts": dict(intent_counts),
        "costs": costs,
        "latencies": latencies,
        "tier_counts": dict(tier_counts),
        "embedding_bins": embedding_bins,
    }


class DriftMonitoringService:
    """Runs all configured drift detectors on trace windows."""

    def __init__(
        self,
        *,
        baselines: BaselineManager | None = None,
        psi_threshold: float = 0.2,
        baseline_window: WindowKind = "7d",
    ) -> None:
        self.baselines = baselines or BaselineManager()
        self.psi_threshold = psi_threshold
        self.baseline_window = baseline_window
        self.detectors: list[DriftDetector] = [
            InputDriftDetector(threshold=psi_threshold),
            OutputDriftDetector(threshold=psi_threshold),
            EmbeddingDriftDetector(threshold=psi_threshold),
            RouterDriftDetector(threshold=psi_threshold),
        ]

    def fit_from_traces(self, traces: list[dict[str, Any]]) -> None:
        features = extract_features(traces)
        for detector in self.detectors:
            detector.fit_baseline(features)
            self.baselines.update_baseline(self.baseline_window, detector.name, features)

    def check_traces(self, traces: list[dict[str, Any]]) -> list[DriftReport]:
        current = extract_features(traces)
        reports: list[DriftReport] = []
        for detector in self.detectors:
            baseline = self.baselines.get_baseline(self.baseline_window, detector.name)
            if baseline is not None:
                detector.fit_baseline(baseline.data)
            elif not detector._baseline:
                continue
            reports.append(detector.check(current))
        return reports
