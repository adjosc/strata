"""Cost and SLO endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from strata.api.deps import get_budget_tracker, get_trace_store
from strata.api.types import JsonDict
from strata.auth.deps import get_principal
from strata.auth.identity import Principal
from strata.monitoring.cost_slo.budgets import BudgetTracker
from strata.monitoring.trace_store import TraceStore

router = APIRouter(prefix="/api/cost", tags=["cost"])


@router.get("/summary")
async def cost_summary(
    window: str = Query("24h"),
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
    try:
        delta = TraceStore.parse_window(window)
    except ValueError:
        delta = TraceStore.parse_window("24h")
    rows = store.query_window(window=delta)
    by_tenant: dict[str, float] = {}
    by_user: dict[str, float] = {}
    for row in rows:
        cost = float(row.get("cost_dollars", 0))
        tenant = str(row.get("tenant_id", "default"))
        user = str(row.get("user_id", "anonymous"))
        by_tenant[tenant] = by_tenant.get(tenant, 0) + cost
        by_user[user] = by_user.get(user, 0) + cost
    return {
        "window": window,
        "total": sum(by_tenant.values()),
        "by_tenant": by_tenant,
        "by_user": by_user,
    }


@router.get("/current")
async def cost_current(
    window: str = Query("24h"),
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
    return await cost_summary(window=window, principal=principal, store=store)


@router.get("/forecast")
async def cost_forecast(
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
    rows = store.read_all()
    daily = sum(float(r.get("cost_dollars", 0)) for r in rows[-100:])
    return {"projected_monthly": round(daily * 30, 2), "sample_size": len(rows[-100:])}


@router.get("/budgets")
async def budget_status(
    principal: Principal = Depends(get_principal),
    tracker: BudgetTracker = Depends(get_budget_tracker),
) -> JsonDict:
    return {"budgets": {k: v.__dict__ for k, v in tracker._state.items()}}  # noqa: SLF001
