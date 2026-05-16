"""Scheduled continuous eval against golden datasets."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from strata.eval.fixtures import DeterministicMockLLM
from strata.eval.harness import EvalHarness, EvalReport
from strata.eval.regression import RegressionDetector
from strata.factory import build_orchestrator


@dataclass
class ContinuousEvalResult:
    """Stored continuous eval run."""

    timestamp: str
    report: dict[str, Any]
    baseline_diff: dict[str, float]
    regressions: list[dict[str, Any]]


class ContinuousEval:
    """Runs eval harness on schedule and compares to rolling baseline."""

    def __init__(
        self,
        *,
        dataset: str = "eval-data/golden",
        results_dir: str = "data/monitoring/quality_eval",
        baseline_days: int = 7,
    ) -> None:
        self.dataset = dataset
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.baseline_days = baseline_days

    def _result_path(self, ts: datetime) -> Path:
        return self.results_dir / f"eval-{ts.strftime('%Y%m%dT%H%M%S')}.json"

    def _load_baseline(self) -> EvalReport | None:
        cutoff = datetime.now(UTC) - timedelta(days=self.baseline_days)
        candidates: list[tuple[datetime, Path]] = []
        for path in self.results_dir.glob("eval-*.json"):
            try:
                ts = datetime.strptime(
                    path.stem.replace("eval-", ""),
                    "%Y%m%dT%H%M%S",
                ).replace(tzinfo=UTC)
            except ValueError:
                continue
            if ts >= cutoff:
                candidates.append((ts, path))
        if not candidates:
            return None
        _, path = min(candidates, key=lambda item: item[0])
        data = json.loads(path.read_text(encoding="utf-8"))
        return EvalReport.model_validate(data["report"])

    async def run(self, *, use_mock_llm: bool = True) -> ContinuousEvalResult:
        client = DeterministicMockLLM() if use_mock_llm else None
        orchestrator = build_orchestrator(client=client)
        baseline = self._load_baseline()
        harness = EvalHarness(orchestrator, self.dataset, baseline=baseline)
        report = await harness.run()
        regressions: list[dict[str, Any]] = []
        if baseline is not None:
            regression = RegressionDetector().compare(report.aggregated, baseline.aggregated)
            regressions = [r.model_dump() for r in regression.regressions]
        ts = datetime.now(UTC)
        result = ContinuousEvalResult(
            timestamp=ts.isoformat(),
            report=report.model_dump(),
            baseline_diff=report.baseline_diff,
            regressions=regressions,
        )
        self._result_path(ts).write_text(json.dumps(result.__dict__, indent=2), encoding="utf-8")
        return result
