"""SLO status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from strata.api.auth import AuthContext, get_auth_context
from strata.api.deps import get_slo_tracker
from strata.monitoring.cost_slo.slo import SLOTracker

router = APIRouter(prefix="/api/slo", tags=["slo"])


@router.get("/status")
async def slo_status(
    window: str = Query("30d"),
    auth: AuthContext = Depends(get_auth_context),
    slo: SLOTracker = Depends(get_slo_tracker),
) -> dict:
    statuses = slo.evaluate(window)
    return {"slos": [s.model_dump() for s in statuses]}


@router.get("/burn_rate")
async def slo_burn_rate(
    auth: AuthContext = Depends(get_auth_context),
    slo: SLOTracker = Depends(get_slo_tracker),
) -> dict:
    alerts = slo.burn_rate_alerts()
    return {"alerts": alerts}
