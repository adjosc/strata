"""SLO definitions, tracking, and burn rate alerts."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class SLODefinition(BaseModel):
    """SLO triplet: objective, target compliance, window."""

    name: str
    metric: str
    target: float
    objective: float = 0.99
    window: str = "30d"


class SLOStatus(BaseModel):
    """Current SLO health."""

    name: str
    compliance: float
    objective: float
    met: bool
    budget_remaining: float
    burn_rate: float
    samples: int


class SLOTracker:
    """Track SLO compliance from trace samples."""

    DEFAULT_SLOS = [
        SLODefinition(name="p50_latency", metric="latency_ms_p50", target=500, objective=0.99),
        SLODefinition(name="p95_latency", metric="latency_ms_p95", target=3000, objective=0.99),
        SLODefinition(name="p99_latency", metric="latency_ms_p99", target=10000, objective=0.99),
        SLODefinition(name="availability", metric="error_rate", target=0.001, objective=0.999),
        SLODefinition(name="cost_per_request", metric="cost_median", target=0.05, objective=0.99),
    ]

    def __init__(
        self,
        *,
        slos: list[SLODefinition] | None = None,
        samples_path: str = "data/monitoring/slo_samples.jsonl",
    ) -> None:
        self.slos = slos or list(self.DEFAULT_SLOS)
        self.samples_path = Path(samples_path)
        self.samples_path.parent.mkdir(parents=True, exist_ok=True)

    def record_sample(self, sample: dict[str, Any]) -> None:
        if "timestamp" not in sample:
            sample = {**sample, "timestamp": datetime.now(UTC).isoformat()}
        with self.samples_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(sample) + "\n")

    def _load_samples(self, window: timedelta) -> list[dict[str, Any]]:
        if not self.samples_path.exists():
            return []
        end = datetime.now(UTC)
        start = end - window
        rows: list[dict[str, Any]] = []
        for line in self.samples_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            ts = datetime.fromisoformat(str(row["timestamp"]).replace("Z", "+00:00"))
            if start <= ts <= end:
                rows.append(row)
        return rows

    @staticmethod
    def _percentile(values: list[float], pct: float) -> float:
        if not values:
            return 0.0
        sorted_vals = sorted(values)
        index = min(len(sorted_vals) - 1, int(len(sorted_vals) * pct))
        return sorted_vals[index]

    def evaluate(self, window: str = "30d") -> list[SLOStatus]:
        delta = timedelta(days=int(window.rstrip("d"))) if window.endswith("d") else timedelta(days=30)
        samples = self._load_samples(delta)
        latencies = [float(s.get("latency_ms", 0)) for s in samples]
        costs = [float(s.get("cost_dollars", 0)) for s in samples]
        errors = [1.0 if s.get("error") else 0.0 for s in samples]
        statuses: list[SLOStatus] = []
        for slo in self.slos:
            compliance = 1.0
            if slo.metric == "latency_ms_p50" and latencies:
                compliance = sum(1 for v in latencies if v <= slo.target) / len(latencies)
            elif slo.metric == "latency_ms_p95" and latencies:
                p95 = self._percentile(latencies, 0.95)
                compliance = 1.0 if p95 <= slo.target else 0.0
            elif slo.metric == "latency_ms_p99" and latencies:
                p99 = self._percentile(latencies, 0.99)
                compliance = 1.0 if p99 <= slo.target else 0.0
            elif slo.metric == "error_rate" and errors:
                rate = sum(errors) / len(errors)
                compliance = 1.0 if rate <= slo.target else 0.0
            elif slo.metric == "cost_median" and costs:
                median = self._percentile(costs, 0.5)
                compliance = 1.0 if median <= slo.target else 0.0
            budget_remaining = max(0.0, compliance - slo.objective)
            burn_rate = (slo.objective - compliance) / max(1, len(samples))
            statuses.append(
                SLOStatus(
                    name=slo.name,
                    compliance=compliance,
                    objective=slo.objective,
                    met=compliance >= slo.objective,
                    budget_remaining=budget_remaining,
                    burn_rate=burn_rate,
                    samples=len(samples),
                ),
            )
        return statuses

    def burn_rate_alerts(self, window: str = "30d", *, threshold: float = 0.01) -> list[str]:
        alerts: list[str] = []
        for status in self.evaluate(window):
            if status.burn_rate > threshold and not status.met:
                alerts.append(f"SLO {status.name} burn rate {status.burn_rate:.4f} exceeds threshold")
        return alerts
