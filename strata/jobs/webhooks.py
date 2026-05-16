"""Webhook subscriptions and delivery."""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class WebhookSubscription(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str = "default"
    url: str
    secret: str
    event_types: list[str] = Field(default_factory=list)
    active: bool = True


@dataclass
class WebhookDispatcher:
    subscriptions: list[WebhookSubscription] = field(default_factory=list)
    dead_letter: list[dict[str, Any]] = field(default_factory=list)
    max_retries: int = 5
    retry_delay_seconds: float = 0.01
    _delivery_log: list[dict[str, Any]] = field(default_factory=list)

    def subscribe(self, subscription: WebhookSubscription) -> None:
        self.subscriptions.append(subscription)

    def unsubscribe(self, sub_id: str) -> None:
        self.subscriptions = [s for s in self.subscriptions if s.id != sub_id]

    @staticmethod
    def sign(payload: bytes, secret: str) -> str:
        return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()

    async def dispatch(self, event_type: str, payload: dict[str, Any]) -> None:
        import aiohttp

        event = {
            "event_type": event_type,
            "timestamp": datetime.now(UTC).isoformat(),
            "payload": payload,
        }
        body = json.dumps(event).encode()
        for sub in self.subscriptions:
            if not sub.active:
                continue
            if sub.event_types and event_type not in sub.event_types:
                continue
            signature = self.sign(body, sub.secret)
            delivered = False
            last_error = ""
            for attempt in range(self.max_retries):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            sub.url,
                            data=body,
                            headers={
                                "Content-Type": "application/json",
                                "X-Strata-Signature": signature,
                            },
                            timeout=aiohttp.ClientTimeout(total=1),
                        ) as resp:
                            if resp.status < 300:
                                delivered = True
                                break
                            last_error = f"HTTP {resp.status}"
                except Exception as exc:
                    last_error = str(exc)
                if attempt + 1 < self.max_retries:
                    import asyncio

                    await asyncio.sleep(self.retry_delay_seconds * (2**attempt))
            self._delivery_log.append(
                {"subscription_id": sub.id, "event_type": event_type, "delivered": delivered},
            )
            if not delivered:
                self.dead_letter.append(
                    {
                        "subscription_id": sub.id,
                        "event_type": event_type,
                        "error": last_error,
                        "timestamp": datetime.now(UTC).isoformat(),
                    },
                )

    def delivery_history(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._delivery_log[-limit:]
