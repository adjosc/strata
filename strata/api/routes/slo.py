"""SLO status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from strata.api.deps import get_slo_tracker
from strata.api.types import JsonDict
from strata.auth.deps import get_principal
from strata.auth.identity import Principal
from strata.monitoring.cost_slo.slo import SLOTracker

router = APIRouter(prefix="/api/slo", tags=["slo"])


@router.get("/status")
async def slo_status(
    window: str = Query("30d"),
    principal: Principal = Depends(get_principal),
    slo: SLOTracker = Depends(get_slo_tracker),
) -> JsonDict:
    statuses = slo.evaluate(window)
    return {"slos": [s.model_dump() for s in statuses]}


@router.get("/burn_rate")
async def slo_burn_rate(
    principal: Principal = Depends(get_principal),
    slo: SLOTracker = Depends(get_slo_tracker),
) -> JsonDict:
    alerts = slo.burn_rate_alerts()
    return {"alerts": alerts}
