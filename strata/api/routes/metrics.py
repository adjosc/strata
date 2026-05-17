"""Metrics and dashboard summary endpoints."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query

from strata.api.deps import get_trace_store
from strata.api.types import JsonDict
from strata.auth.deps import get_principal
from strata.auth.identity import Principal
from strata.monitoring.trace_store import TraceStore
from strata.observability import MetricsRegistry

router = APIRouter(prefix="/api/metrics", tags=["metrics"])

_registry = MetricsRegistry()


@router.get("")
async def get_metrics(
    principal: Principal = Depends(get_principal),
) -> JsonDict:
    return {"metrics": _registry.prometheus_text().splitlines()[:200]}


@router.get("/timeseries")
async def metrics_timeseries(
    window: str = Query("7d"),
    bucket: str = Query("1h"),
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
    try:
        delta = TraceStore.parse_window(window)
    except ValueError:
        delta = timedelta(days=7)
    try:
        bucket_delta = TraceStore.parse_window(bucket)
    except ValueError:
        bucket_delta = timedelta(hours=1)
    end = datetime.now(UTC)
    series = store.query_timeseries(window=delta, end=end, bucket=bucket_delta)
    return {"window": window, "bucket": bucket, "series": series}


@router.get("/summary")
async def dashboard_summary(
    window: str = Query("24h"),
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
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
