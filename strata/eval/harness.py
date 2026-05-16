"""Main eval runner for STRATA golden datasets."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from strata.contracts import AgentRequest, Tier
from strata.eval.datasets import (
    EvalDataset,
    EvalExample,
    filter_by_tags,
    load_dataset,
    tier_from_name,
)
from strata.eval.metrics import (
    cost_regression,
    ece,
    latency_regression,
    per_tier_quality,
    response_correctness,
    routing_accuracy,
    routing_efficiency,
)
from strata.eval.regression import RegressionDetector, RegressionReport
from strata.orchestrator import Orchestrator


class ExampleResult(BaseModel):
    """Per-example eval outcome."""

    example_id: str
    tags: list[str] = Field(default_factory=list)
    predicted_tier: str | None = None
    expected_tier: str | None = None
    predicted_intent: str | None = None
    expected_intent: str | None = None
    routing_correct: float = 0.0
    routing_efficiency: float = 0.0
    response_correct: bool = True
    confidence: float = 0.0
    latency_ms: float = 0.0
    cost_dollars: float = 0.0
    passed: bool = True
    errors: list[str] = Field(default_factory=list)


class EvalReport(BaseModel):
    """Aggregated eval report."""

    dataset: str
    example_count: int
    results: list[ExampleResult] = Field(default_factory=list)
    aggregated: dict[str, float] = Field(default_factory=dict)
    baseline_diff: dict[str, float] = Field(default_factory=dict)


class EvalHarness:
    """Runs golden datasets against an orchestrator."""

    def __init__(
        self,
        orchestrator: Orchestrator,
        dataset_path: str,
        *,
        baseline: EvalReport | None = None,
    ) -> None:
        self._orchestrator = orchestrator
        self._dataset_path = dataset_path
        self._baseline = baseline

    async def run(self) -> EvalReport:
        """Run all examples in the dataset."""
        dataset = load_dataset(self._dataset_path)
        return await self._run_dataset(dataset)

    async def run_filtered(self, tags: list[str]) -> EvalReport:
        """Run only examples matching tags."""
        dataset = filter_by_tags(load_dataset(self._dataset_path), tags)
        return await self._run_dataset(dataset)

    def compare(self, current: EvalReport, baseline: EvalReport) -> RegressionReport:
        """Compare current report to baseline."""
        return RegressionDetector().compare(current.aggregated, baseline.aggregated)

    async def _run_dataset(self, dataset: EvalDataset) -> EvalReport:
        results: list[ExampleResult] = []
        confidences: list[float] = []
        correctness: list[float] = []
        traces: list[dict[str, Any]] = []

        for example in dataset.examples:
            result = await self._run_example(example)
            results.append(result)
            confidences.append(result.confidence)
            correctness.append(result.routing_correct)
            traces.append(
                {
                    "predicted_tier": result.predicted_tier,
                    "routing_correct": result.routing_correct,
                    "confidence": result.confidence,
                },
            )

        aggregated = self._aggregate(results, confidences, correctness, traces)
        report = EvalReport(
            dataset=dataset.name,
            example_count=len(results),
            results=results,
            aggregated=aggregated,
        )
        if self._baseline is not None:
            report.baseline_diff = {
                key: float(report.aggregated.get(key, 0.0))
                - float(self._baseline.aggregated.get(key, 0.0))
                for key in set(report.aggregated) | set(self._baseline.aggregated)
            }
        return report

    async def _run_example(self, example: EvalExample) -> ExampleResult:
        request = AgentRequest(
            content=example.input,
            user_id=example.user_id,
            session_id=example.session_id,
            tenant_id=example.tenant_id,
        )
        errors: list[str] = []
        start = time.perf_counter()

        routing = await self._orchestrator._triage.route(request, self._orchestrator._memory)
        predicted_tier = routing.target_tier
        expected_tier = tier_from_name(example.expected.tier) if example.expected.tier else None

        response = await self._orchestrator.handle(request)
        latency_ms = (time.perf_counter() - start) * 1000

        route_acc = (
            routing_accuracy(predicted_tier, expected_tier)
            if expected_tier is not None
            else 1.0
        )
        route_eff = (
            routing_efficiency(predicted_tier, expected_tier)
            if expected_tier is not None
            else 0.0
        )

        resp_ok = response_correctness(response.content, example.expected.response_contains)
        if example.expected.intent and routing.intent != example.expected.intent:
            errors.append(f"intent: expected {example.expected.intent}, got {routing.intent}")
        exp_complexity = example.expected.complexity
        if exp_complexity is not None and routing.complexity != exp_complexity:
            errors.append(
                f"complexity: expected {example.expected.complexity}, got {routing.complexity}",
            )
        if example.expected.risk and routing.risk != example.expected.risk:
            errors.append(f"risk: expected {example.expected.risk}, got {routing.risk}")
        if expected_tier is not None and predicted_tier != expected_tier:
            errors.append(
                f"tier: expected {expected_tier.name}, got {predicted_tier.name}",
            )
        if not resp_ok:
            errors.append("response missing expected substrings")

        cost = response.trace.cost_incurred.dollars
        max_cost = example.expected.max_cost_dollars
        if max_cost is not None and cost > max_cost:
            errors.append(f"cost {cost:.4f} exceeds max {example.expected.max_cost_dollars}")
        if (
            example.expected.max_latency_ms is not None
            and latency_ms > example.expected.max_latency_ms
        ):
            max_lat = example.expected.max_latency_ms
            errors.append(f"latency {latency_ms:.1f}ms exceeds max {max_lat}")

        passed = not errors
        return ExampleResult(
            example_id=example.id,
            tags=example.tags,
            predicted_tier=predicted_tier.name,
            expected_tier=expected_tier.name if expected_tier else None,
            predicted_intent=routing.intent,
            expected_intent=example.expected.intent,
            routing_correct=route_acc,
            routing_efficiency=route_eff,
            response_correct=resp_ok,
            confidence=response.trace.confidence,
            latency_ms=latency_ms,
            cost_dollars=cost,
            passed=passed,
            errors=errors,
        )

    def _aggregate(
        self,
        results: list[ExampleResult],
        confidences: list[float],
        correctness: list[float],
        traces: list[dict[str, Any]],
    ) -> dict[str, float]:
        if not results:
            return {}
        routing_acc = sum(r.routing_correct for r in results) / len(results)
        pass_rate = sum(1.0 for r in results if r.passed) / len(results)
        mean_latency = sum(r.latency_ms for r in results) / len(results)
        mean_cost = sum(r.cost_dollars for r in results) / len(results)
        aggregated: dict[str, float] = {
            "routing_accuracy": routing_acc,
            "pass_rate": pass_rate,
            "mean_latency_ms": mean_latency,
            "mean_cost_dollars": mean_cost,
            "ece": ece(confidences, correctness),
        }
        if self._baseline is not None:
            base_latency = float(self._baseline.aggregated.get("mean_latency_ms", mean_latency))
            base_cost = float(self._baseline.aggregated.get("mean_cost_dollars", mean_cost))
            aggregated["mean_latency_ratio"] = latency_regression(mean_latency, base_latency)
            aggregated["mean_cost_ratio"] = cost_regression(mean_cost, base_cost)
        for tier in (Tier.PLAYBOOK, Tier.SMALL_LLM, Tier.FULL_LLM, Tier.REASONING):
            tier_stats = per_tier_quality(traces, tier)
            aggregated[f"tier_{tier.name.lower()}_accuracy"] = tier_stats["accuracy"]
        return aggregated

    @staticmethod
    def load_report(path: str | Path) -> EvalReport:
        """Load a serialized eval report."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return EvalReport.model_validate(data)

    def save_report(self, report: EvalReport, path: str | Path) -> None:
        """Persist report as JSON."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(report.model_dump_json(indent=2), encoding="utf-8")
