"""Trace list and detail endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from strata.api.deps import ListParams, get_trace_store, paginate
from strata.api.schemas import TraceDetail, TraceSummary
from strata.api.types import JsonDict
from strata.auth.deps import get_principal
from strata.auth.identity import Principal, PrincipalType, Role
from strata.monitoring.trace_store import TraceStore

router = APIRouter(prefix="/api/traces", tags=["traces"])


def _to_summary(row: dict[str, Any]) -> TraceSummary:
    return TraceSummary(
        trace_id=str(row.get("trace_id", row.get("request_id", ""))),
        timestamp=str(row.get("timestamp", "")),
        tenant_id=row.get("tenant_id"),
        user_id=row.get("user_id"),
        intent=row.get("intent"),
        tier_used=row.get("tier_used"),
        latency_ms=float(row.get("latency_ms", 0)),
        cost_dollars=float(row.get("cost_dollars", 0)),
        outcome=row.get("outcome"),
        confidence=float(row.get("confidence", 0)),
    )


@router.get("")
async def list_traces(
    params: ListParams = Depends(),
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
    rows = store.read_all()
    restricted_user = (
        principal.type == PrincipalType.USER
        and not principal.has_role(Role.EDITOR)
        and not principal.has_role(Role.APPROVER)
        and not principal.has_role(Role.ADMIN)
        and not principal.has_role(Role.SUPER_ADMIN)
    )
    if restricted_user:
        rows = [r for r in rows if str(r.get("user_id", "")) == principal.id]
    summaries = [_to_summary(r).model_dump() for r in rows]
    return paginate(
        summaries,
        page=params.page,
        page_size=params.page_size,
        sort=params.sort,
        filters=params.filters,
    ).model_dump()


@router.get("/{trace_id}")
async def get_trace(
    trace_id: str,
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> TraceDetail:
    for row in store.read_all():
        rid = str(row.get("trace_id", row.get("request_id", "")))
        if rid == trace_id:
            return TraceDetail(
                trace_id=rid,
                input=str(row.get("input", "")),
                response=str(row.get("response", row.get("output", ""))),
                history=list(row.get("history", [])),
                spans=list(row.get("spans", [])),
                metadata={k: v for k, v in row.items() if k not in ("input", "response", "history", "spans")},
            )
    raise HTTPException(status_code=404, detail="Trace not found")


@router.get("/{trace_id}/spans")
async def get_trace_spans(
    trace_id: str,
    principal: Principal = Depends(get_principal),
    store: TraceStore = Depends(get_trace_store),
) -> JsonDict:
    detail = await get_trace(trace_id, principal, store)
    return {"trace_id": trace_id, "spans": detail.spans}
