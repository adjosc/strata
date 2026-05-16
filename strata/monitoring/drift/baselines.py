"""Reference distribution storage for drift detection."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

WindowKind = Literal["7d", "30d", "all"]


@dataclass
class Distribution:
    """Stored reference distribution snapshot."""

    name: str
    window: WindowKind
    data: dict[str, Any]
    version: int = 1
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class BaselineManager:
    """Versioned baseline storage with rolling windows."""

    def __init__(self, root: str = "data/monitoring/baselines") -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, name: str, window: WindowKind) -> Path:
        return self._root / f"{name}_{window}.json"

    def update_baseline(self, window: WindowKind, name: str, data: dict[str, Any]) -> Distribution:
        path = self._path(name, window)
        version = 1
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            version = int(existing.get("version", 0)) + 1
        dist = Distribution(name=name, window=window, data=data, version=version)
        path.write_text(json.dumps(dist.__dict__, indent=2), encoding="utf-8")
        return dist

    def get_baseline(self, window: WindowKind, name: str) -> Distribution | None:
        path = self._path(name, window)
        if not path.exists():
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
        return Distribution(**raw)

    def list_baselines(self) -> list[str]:
        return [p.stem for p in self._root.glob("*.json")]
