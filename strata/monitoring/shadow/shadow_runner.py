"""Parallel shadow execution without affecting production."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from strata.contracts import AgentRequest, AgentResponse
from strata.monitoring.shadow.comparator import ComparisonReport, OutputComparator
from strata.monitoring.shadow.sampler import ShadowSampler
from strata.orchestrator import Orchestrator
from strata.training.distillation.formatter import TrainingFormatter


@dataclass
class ShadowConfig:
    """Shadow mode configuration."""

    candidate_id: str = "candidate"
    enabled: bool = False
    sample_fraction: float = 0.10


class ShadowRunner:
    """Fan-out production requests to a shadow orchestrator."""

    def __init__(
        self,
        production: Orchestrator,
        shadow: Orchestrator,
        *,
        sampler: ShadowSampler | None = None,
        comparator: OutputComparator | None = None,
        storage_path: str = "data/monitoring/shadow/comparisons.jsonl",
        tenant_opt_in: set[str] | None = None,
    ) -> None:
        self.production = production
        self.shadow = shadow
        self.sampler = sampler or ShadowSampler(fraction=0.10)
        self.comparator = comparator or OutputComparator()
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.tenant_opt_in = tenant_opt_in or set()
        self._queue: asyncio.Queue[ComparisonReport | None] = asyncio.Queue()
        self._enabled = False
        self._redactor = TrainingFormatter()

    def start(self) -> None:
        self._enabled = True

    def stop(self) -> None:
        self._enabled = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def handle(self, request: AgentRequest, *, intent: str | None = None) -> AgentResponse:
        """Run production path and optionally shadow in background."""
        prod_response = await self.production.handle(request)
        if self._enabled and self._should_shadow(request, intent):
            asyncio.create_task(self._run_shadow(request, prod_response, intent))
        return prod_response

    def _should_shadow(self, request: AgentRequest, intent: str | None) -> bool:
        if request.tenant_id and self.tenant_opt_in and request.tenant_id not in self.tenant_opt_in:
            return False
        return self.sampler.should_shadow(request, intent=intent)

    async def _run_shadow(
        self,
        request: AgentRequest,
        prod_response: AgentResponse,
        intent: str | None,
    ) -> None:
        try:
            shadow_response = await self.shadow.handle(request)
            prod_record = self._to_record(prod_response, intent)
            shadow_record = self._to_record(shadow_response, intent)
            report = await self.comparator.compare(
                trace_id=request.trace_id,
                prod=prod_record,
                shadow=shadow_record,
            )
            self._persist(report, request, prod_record, shadow_record)
            await self._queue.put(report)
        except Exception as exc:  # noqa: BLE001
            from strata.observability import get_logger

            get_logger(__name__).warning("shadow_execution_failed", error=str(exc))

    def _to_record(self, response: AgentResponse, intent: str | None) -> dict[str, Any]:
        return {
            "content": response.content,
            "tier_used": response.trace.tier_used.name,
            "cost_dollars": response.trace.cost_incurred.dollars,
            "latency_ms": response.trace.cost_incurred.latency_ms,
            "tools_called": response.trace.cost_incurred.tools_called,
            "intent": intent,
        }

    def _persist(
        self,
        report: ComparisonReport,
        request: AgentRequest,
        prod: dict[str, Any],
        shadow: dict[str, Any],
    ) -> None:
        redacted_input = self._redactor.redact_pii(request.content)
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "trace_id": request.trace_id,
            "report": report.model_dump(),
            "input_redacted": redacted_input,
            "prod_tier": prod.get("tier_used"),
            "shadow_tier": shadow.get("tier_used"),
        }
        with self.storage_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload) + "\n")

    def load_reports(self) -> list[ComparisonReport]:
        if not self.storage_path.exists():
            return []
        reports: list[ComparisonReport] = []
        for line in self.storage_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                reports.append(ComparisonReport.model_validate(row["report"]))
        return reports
