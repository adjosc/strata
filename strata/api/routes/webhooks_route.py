"""Webhook subscription API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from strata.api.deps import get_webhook_dispatcher
from strata.api.types import JsonDict
from strata.auth.authorization import AuthorizationService
from strata.auth.identity import Principal, PrincipalType, Role
from strata.jobs.webhooks import WebhookDispatcher, WebhookSubscription

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])
_authz = AuthorizationService()


class WebhookBody(BaseModel):
    url: str
    secret: str
    event_types: list[str] = Field(default_factory=list)
    tenant_id: str = "default"


def _principal(request: Request) -> Principal:
    p: Principal | None = getattr(request.state, "principal", None)
    if p is None:
        return Principal(id="anon", type=PrincipalType.ANONYMOUS, roles=[Role.VIEWER])
    return p


@router.get("")
async def list_webhooks(
    request: Request,
    dispatcher: WebhookDispatcher = Depends(get_webhook_dispatcher),
) -> JsonDict:
    _authz.require(_principal(request), "webhooks:read")
    tenant = _principal(request).tenant_id or "default"
    subs = [s for s in dispatcher.subscriptions if s.tenant_id == tenant]
    return {"subscriptions": [s.model_dump() for s in subs]}


@router.post("")
async def create_webhook(
    body: WebhookBody,
    request: Request,
    dispatcher: WebhookDispatcher = Depends(get_webhook_dispatcher),
) -> JsonDict:
    _authz.require(_principal(request), "webhooks:write")
    sub = WebhookSubscription(
        tenant_id=body.tenant_id,
        url=body.url,
        secret=body.secret,
        event_types=body.event_types,
    )
    dispatcher.subscribe(sub)
    return {"subscription": sub.model_dump()}


@router.delete("/{sub_id}")
async def delete_webhook(
    sub_id: str,
    request: Request,
    dispatcher: WebhookDispatcher = Depends(get_webhook_dispatcher),
) -> JsonDict:
    _authz.require(_principal(request), "webhooks:write")
    dispatcher.unsubscribe(sub_id)
    return {"status": "deleted"}


@router.post("/{sub_id}/test")
async def test_webhook(
    sub_id: str,
    request: Request,
    dispatcher: WebhookDispatcher = Depends(get_webhook_dispatcher),
) -> JsonDict:
    _authz.require(_principal(request), "webhooks:write")
    if not any(s.id == sub_id for s in dispatcher.subscriptions):
        raise HTTPException(status_code=404, detail="Subscription not found")
    await dispatcher.dispatch("webhook.test", {"subscription_id": sub_id})
    return {"status": "sent"}
