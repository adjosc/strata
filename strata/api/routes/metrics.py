"""Metrics and dashboard summary endpoints."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query

from strata.api.auth import AuthContext, get_auth_context
from strata.api.deps import get_trace_store
from strata.monitoring.trace_store import TraceStore
from strata.observability import MetricsRegistry

router = APIRouter(prefix="/api/metrics", tags=["metrics"])

_registry = MetricsRegistry()


@router.get("")
async def get_metrics(
    auth: AuthContext = Depends(get_auth_context),
) -> dict:
    return {"metrics": _registry.prometheus_text().splitlines()[:200]}


@router.get("/summary")
async def dashboard_summary(
    window: str = Query("24h"),
    auth: AuthContext = Depends(get_auth_context),
    store: TraceStore = Depends(get_trace_store),
) -> dict:
    try:
        delta = TraceStore.parse_window(window)
    except ValueError:
        delta = timedelta(hours=24)
    end = datetime.now(UTC)
    rows = store.query_window(window=delta, end=end)
    tiers = Counter(str(r.get("tier_used", "unknown")) for r in rows)
    total_cost = sum(float(r.get("cost_dollars", 0)) for r in rows)
    latencies = [float(r.get("latency_ms", 0)) for r in rows if r.get("latency_ms")]
    avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
    return {
        "window": window,
        "request_count": len(rows),
        "total_cost_dollars": round(total_cost, 4),
        "avg_latency_ms": round(avg_latency, 2),
        "tier_distribution": dict(tiers),
        "error_rate": sum(1 for r in rows if r.get("outcome") == "error") / max(len(rows), 1),
    }
