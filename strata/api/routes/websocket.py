"""WebSocket live metrics stream."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from strata.api.deps import get_trace_store
from strata.observability import MetricsRegistry

router = APIRouter(tags=["websocket"])

_registry = MetricsRegistry()


@router.websocket("/api/live/traces")
@router.websocket("/api/live/metrics")
@router.websocket("/ws/live")
async def live_metrics(websocket: WebSocket) -> None:
    await websocket.accept()
    store = get_trace_store()
    try:
        while True:
            rows = store.read_all()
            recent = rows[-10:] if rows else []
            payload = {
                "type": "tick",
                "trace_count": len(rows),
                "recent": recent,
                "metrics_lines": len(_registry.prometheus_text().splitlines()),
            }
            await websocket.send_text(json.dumps(payload, default=str))
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        return
