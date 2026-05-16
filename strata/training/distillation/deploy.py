"""Canary deployment with auto-rollback for distilled students."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CanaryState:
    """Runtime canary deployment state."""

    version: str
    fraction: float
    started_at: float = field(default_factory=time.time)
    rolled_back: bool = False
    metrics: dict[str, float] = field(default_factory=dict)


class CanaryDeployer:
    """Deploy candidate with gradual ramp and auto-rollback."""

    def __init__(
        self,
        *,
        quality_drop_pp: float = 0.03,
        latency_increase: float = 0.20,
        cost_increase: float = 0.15,
        state_path: str = "data/distillation/canary_state.json",
    ) -> None:
        self.quality_drop_pp = quality_drop_pp
        self.latency_increase = latency_increase
        self.cost_increase = cost_increase
        self._state_path = Path(state_path)

    def deploy(self, version: str, fraction: float = 0.05) -> CanaryState:
        state = CanaryState(version=version, fraction=fraction)
        self._save(state)
        return state

    def check_rollback(self, control: dict[str, float], candidate: dict[str, float]) -> bool:
        """Return True if rollback should trigger."""
        if candidate.get("safety_failures", 0) > 0:
            return True
        if control.get("quality", 0) - candidate.get("quality", 0) > self.quality_drop_pp:
            return True
        base_lat = control.get("latency_p99", 1.0)
        if candidate.get("latency_p99", 0) > base_lat * (1.0 + self.latency_increase):
            return True
        base_cost = control.get("cost", 1.0)
        return candidate.get("cost", 0) > base_cost * (1.0 + self.cost_increase)

    def rollback(self, version: str) -> CanaryState:
        state = CanaryState(version=version, fraction=0.0, rolled_back=True)
        self._save(state)
        return state

    def ramp_schedule(self) -> list[float]:
        """Gradual ramp fractions over 7 days."""
        return [0.05, 0.25, 0.50, 1.0]

    def _save(self, state: CanaryState) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "version": state.version,
            "fraction": state.fraction,
            "started_at": state.started_at,
            "rolled_back": state.rolled_back,
            "metrics": state.metrics,
        }
        self._state_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
