"""Append-only trace store for monitoring pipelines."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any


def _parse_ts(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=UTC)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


@dataclass
class TraceStore:
    """JSONL-backed trace storage."""

    path: str = "data/traces/requests.jsonl"

    def append(self, record: dict[str, Any]) -> None:
        target = Path(self.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if "timestamp" not in record:
            record = {**record, "timestamp": datetime.now(UTC).isoformat()}
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, default=str) + "\n")

    def read_all(self) -> list[dict[str, Any]]:
        target = Path(self.path)
        if not target.exists():
            return []
        rows: list[dict[str, Any]] = []
        for line in target.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    def query_window(
        self,
        *,
        window: timedelta,
        end: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Return traces within [end - window, end]."""
        end_time = end or datetime.now(UTC)
        start_time = end_time - window
        result: list[dict[str, Any]] = []
        for row in self.read_all():
            ts = _parse_ts(row.get("timestamp"))
            if ts is None:
                continue
            if start_time <= ts <= end_time:
                result.append(row)
        return result

    @staticmethod
    def parse_window(window: str) -> timedelta:
        """Parse window strings like 1h, 7d, 30d."""
        normalized = window.strip().lower()
        if normalized.endswith("h"):
            return timedelta(hours=int(normalized[:-1]))
        if normalized.endswith("d"):
            return timedelta(days=int(normalized[:-1]))
        if normalized.endswith("m"):
            return timedelta(minutes=int(normalized[:-1]))
        raise ValueError(f"Unsupported window: {window}")
