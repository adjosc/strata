"""Historical traffic replay against candidate orchestrators."""

from __future__ import annotations

import re
from typing import Any

from strata.contracts import AgentRequest
from strata.monitoring.shadow.comparator import OutputComparator
from strata.monitoring.trace_store import TraceStore
from strata.orchestrator import Orchestrator

DATE_PATTERNS = [
    re.compile(r"\b20\d{2}-\d{2}-\d{2}\b"),
    re.compile(r"\btoday\b", re.IGNORECASE),
    re.compile(r"\bnow\b", re.IGNORECASE),
]


class TrafficReplay:
    """Re-issue historical traces through a candidate orchestrator."""

    def __init__(
        self,
        orchestrator: Orchestrator,
        *,
        trace_store: TraceStore | None = None,
        comparator: OutputComparator | None = None,
    ) -> None:
        self.orchestrator = orchestrator
        self.trace_store = trace_store or TraceStore()
        self.comparator = comparator or OutputComparator()

    @staticmethod
    def strip_time_sensitive(text: str) -> str:
        redacted = text
        for pattern in DATE_PATTERNS:
            redacted = pattern.sub("[DATE]", redacted)
        return redacted

    async def replay_window(self, window: str, *, limit: int = 100) -> list[dict[str, Any]]:
        traces = self.trace_store.query_window(window=TraceStore.parse_window(window))[:limit]
        results: list[dict[str, Any]] = []
        for row in traces:
            content = self.strip_time_sensitive(str(row.get("input", "")))
            request = AgentRequest(
                content=content,
                user_id=str(row.get("user_id", "replay")),
                trace_id=f"replay-{row.get('trace_id', 'unknown')}",
                tenant_id=row.get("tenant_id"),
            )
            response = await self.orchestrator.handle(request)
            results.append(
                {
                    "trace_id": request.trace_id,
                    "historical_tier": row.get("tier_used"),
                    "new_tier": response.trace.tier_used.name,
                    "historical_content": row.get("response", ""),
                    "new_content": response.content,
                },
            )
        return results
