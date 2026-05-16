"""Drift detection API endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query

from strata.api.deps import get_trace_store
from strata.api.types import JsonDict
from strata.auth.deps import get_principal
from strata.auth.identity import Principal
from strata.monitoring.drift.baselines import BaselineManager
from strata.monitoring.drift.detectors import DriftMonitoringService
from strata.monitoring.trace_store import TraceStore

router = APIRouter(prefix="/api/drift", tags=["drift"])


@router.get("/current")
@router.get("/status")
async def drift_current(
    window: str = Query("7d"),
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
    try:
        delta = TraceStore.parse_window(window)
    except ValueError:
        delta = TraceStore.parse_window("7d")
    recent = store.query_window(window=delta)
    if len(recent) < 3:
        return {"window": window, "reports": [], "status": "insufficient_data"}
    service = DriftMonitoringService(baselines=BaselineManager())
    service.fit_from_traces(recent)
    reports = service.check_traces(recent)
    return {
        "window": window,
        "reports": [r.model_dump() for r in reports],
        "status": "ok",
    }


@router.get("/history")
async def drift_history(principal: Principal = Depends(get_principal)) -> JsonDict:
    history_path = Path("data/monitoring/drift_history.jsonl")
    if not history_path.exists():
        return {"events": []}
    import json

    events = [json.loads(line) for line in history_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {"events": events[-50:]}


@router.get("/baselines")
async def drift_baselines(principal: Principal = Depends(get_principal)) -> JsonDict:
    mgr = BaselineManager()
    root = mgr._root  # noqa: SLF001
    names = [p.stem for p in root.glob("*.json")] if root.exists() else []
    return {"baselines": names}
