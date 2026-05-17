"""Agent streaming endpoints (SSE and WebSocket)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from strata.api.deps import get_orchestrator
from strata.auth.authorization import AuthorizationService
from strata.auth.identity import Principal, PrincipalType, Role
from strata.contracts import AgentRequest
from strata.orchestrator import Orchestrator
from strata.streaming.cancellation import CancellationToken
from strata.streaming.events import StreamEventType

router = APIRouter(prefix="/api/agent", tags=["agent"])
_authz = AuthorizationService()


class StreamRequestBody(BaseModel):
    content: str
    user_id: str | None = None
    tenant_id: str | None = None
    session_id: str | None = None
    metadata: dict[str, Any] = {}


def _principal(request: Request) -> Principal:
    p: Principal | None = getattr(request.state, "principal", None)
    if p is None:
        return Principal(id="anonymous", type=PrincipalType.ANONYMOUS, roles=[Role.VIEWER])
    return p


@router.post("/stream")
async def stream_agent(
    body: StreamRequestBody,
    request: Request,
    orch: Orchestrator = Depends(get_orchestrator),
) -> StreamingResponse:
    principal = _principal(request)
    _authz.require(principal, "traces:read", resource_tenant_id=body.tenant_id)

    agent_request = AgentRequest(
        content=body.content,
        user_id=body.user_id or (principal.id if principal.type.value == "user" else None),
        tenant_id=body.tenant_id or principal.tenant_id,
        session_id=body.session_id,
        metadata=body.metadata,
    )
    cancel = CancellationToken()

    async def event_generator() -> AsyncIterator[str]:
        async for event in orch.handle_stream(agent_request, cancel=cancel):
            yield event.to_sse()

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.websocket("/ws")
async def agent_ws(websocket: WebSocket, orch: Orchestrator = Depends(get_orchestrator)) -> None:
    await websocket.accept()
    cancel = CancellationToken()
    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            if msg.get("type") == "cancel":
                cancel.cancel()
                await websocket.send_json({"type": StreamEventType.CANCELLED})
                continue
            body = StreamRequestBody.model_validate(msg)
            agent_request = AgentRequest(
                content=body.content,
                user_id=body.user_id,
                tenant_id=body.tenant_id,
                session_id=body.session_id,
                metadata=body.metadata,
            )
            async for event in orch.handle_stream(agent_request, cancel=cancel):
                await websocket.send_json(event.model_dump(mode="json"))
    except WebSocketDisconnect:
        cancel.cancel()
