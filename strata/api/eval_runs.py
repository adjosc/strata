"""In-memory eval run store for dashboard API."""

from __future__ import annotations

from typing import Any

_eval_runs: dict[str, dict[str, Any]] = {}


def store_eval_run(run_id: str, summary: dict[str, Any]) -> None:
    _eval_runs[run_id] = summary


def get_eval_run(run_id: str) -> dict[str, Any] | None:
    return _eval_runs.get(run_id)


def list_eval_runs(limit: int = 20) -> list[dict[str, Any]]:
    runs = sorted(_eval_runs.values(), key=lambda r: r.get("run_id", ""), reverse=True)
    return runs[:limit]
