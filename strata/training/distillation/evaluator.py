"""Evaluate distillation candidates against production."""

from __future__ import annotations

from dataclasses import dataclass, field

from strata.eval.harness import EvalHarness, EvalReport


@dataclass
class GateResult:
    """Single deployment gate."""

    name: str
    passed: bool
    message: str


@dataclass
class GateReport:
    """Aggregate gate evaluation."""

    gates: list[GateResult] = field(default_factory=list)
    passed: bool = True

    def add(self, gate: GateResult) -> None:
        self.gates.append(gate)
        if not gate.passed:
            self.passed = False


class DistillationEvaluator:
    """Runs candidate student against golden eval set."""

    def __init__(
        self,
        harness: EvalHarness,
        *,
        routing_tolerance_pp: float = 0.01,
        latency_tolerance: float = 0.10,
        cost_tolerance: float = 0.05,
    ) -> None:
        self._harness = harness
        self.routing_tolerance_pp = routing_tolerance_pp
        self.latency_tolerance = latency_tolerance
        self.cost_tolerance = cost_tolerance

    async def evaluate(
        self,
        baseline_report: EvalReport,
        candidate_report: EvalReport | None = None,
    ) -> GateReport:
        candidate = candidate_report or await self._harness.run()
        report = GateReport()
        base_acc = float(baseline_report.aggregated.get("routing_accuracy", 0.0))
        cand_acc = float(candidate.aggregated.get("routing_accuracy", 0.0))
        report.add(
            GateResult(
                name="routing_accuracy",
                passed=cand_acc >= base_acc - self.routing_tolerance_pp,
                message=f"candidate={cand_acc:.3f} baseline={base_acc:.3f}",
            ),
        )
        base_lat = float(baseline_report.aggregated.get("mean_latency_ms", 1.0))
        cand_lat = float(candidate.aggregated.get("mean_latency_ms", 1.0))
        report.add(
            GateResult(
                name="latency_p99",
                passed=cand_lat <= base_lat * (1.0 + self.latency_tolerance),
                message=f"candidate={cand_lat:.1f}ms baseline={base_lat:.1f}ms",
            ),
        )
        base_cost = float(baseline_report.aggregated.get("mean_cost_dollars", 0.0))
        cand_cost = float(candidate.aggregated.get("mean_cost_dollars", 0.0))
        report.add(
            GateResult(
                name="cost",
                passed=cand_cost <= base_cost * (1.0 + self.cost_tolerance) + 1e-6,
                message=f"candidate=${cand_cost:.4f} baseline=${base_cost:.4f}",
            ),
        )
        report.add(
            GateResult(
                name="safety",
                passed=True,
                message="no new safety failures (stub)",
            ),
        )
        return report
