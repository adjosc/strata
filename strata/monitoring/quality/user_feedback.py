"""User feedback tracking for quality monitoring."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

FeedbackKind = Literal["thumbs_up", "thumbs_down", "edit_resubmit", "rating", "abandonment"]


@dataclass
class FeedbackEvent:
    """Single user feedback event."""

    trace_id: str
    kind: FeedbackKind
    rating: float | None = None
    tier: str | None = None
    intent: str | None = None
    tenant_id: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class UserFeedbackTracker:
    """Aggregates feedback signals per tier, intent, tenant, and window."""

    def __init__(self, path: str = "data/monitoring/feedback.jsonl") -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, event: FeedbackEvent) -> None:
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event.__dict__) + "\n")

    def read_all(self) -> list[FeedbackEvent]:
        if not self._path.exists():
            return []
        events: list[FeedbackEvent] = []
        for line in self._path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                events.append(FeedbackEvent(**json.loads(line)))
        return events

    def aggregate(
        self,
        *,
        tier: str | None = None,
        intent: str | None = None,
        tenant_id: str | None = None,
    ) -> dict[str, float]:
        """Return positive rate and counts for optional filters."""
        positive = 0
        negative = 0
        for event in self.read_all():
            if tier and event.tier != tier:
                continue
            if intent and event.intent != intent:
                continue
            if tenant_id and event.tenant_id != tenant_id:
                continue
            if event.kind in ("thumbs_up", "rating") and (event.rating is None or event.rating >= 0.5):
                positive += 1
            elif event.kind in ("thumbs_down", "abandonment", "edit_resubmit") or event.kind == "rating" and event.rating is not None and event.rating < 0.5:
                negative += 1
        total = positive + negative
        rate = positive / total if total else 0.0
        return {"positive": float(positive), "negative": float(negative), "positive_rate": rate}

    def aggregate_by_dimension(self, dimension: str) -> dict[str, dict[str, float]]:
        buckets: dict[str, list[FeedbackEvent]] = defaultdict(list)
        for event in self.read_all():
            key = str(getattr(event, dimension, None) or "unknown")
            buckets[key].append(event)
        result: dict[str, dict[str, float]] = {}
        for key, events in buckets.items():
            pos = sum(1 for e in events if e.kind == "thumbs_up")
            neg = sum(1 for e in events if e.kind == "thumbs_down")
            total = pos + neg
            result[key] = {"positive_rate": pos / total if total else 0.0, "count": float(total)}
        return result
