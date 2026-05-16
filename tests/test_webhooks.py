"""Webhook delivery tests."""

from __future__ import annotations

import pytest

from strata.jobs.webhooks import WebhookDispatcher, WebhookSubscription


def test_hmac_signing() -> None:
    secret = "test-secret"
    body = b'{"event":"test"}'
    sig = WebhookDispatcher.sign(body, secret)
    assert len(sig) == 64


@pytest.mark.asyncio
async def test_dead_letter_on_failure() -> None:
    dispatcher = WebhookDispatcher(max_retries=1, retry_delay_seconds=0.001)
    dispatcher.subscribe(
        WebhookSubscription(
            url="http://127.0.0.1:1/",
            secret="s",
            event_types=["alert.fired"],
        ),
    )
    await dispatcher.dispatch("alert.fired", {})
    assert len(dispatcher.dead_letter) >= 1


@pytest.mark.asyncio
async def test_dispatch_skips_inactive() -> None:
    dispatcher = WebhookDispatcher(max_retries=1, retry_delay_seconds=0.01)
    sub = WebhookSubscription(url="http://127.0.0.1:1/", secret="s", active=False)
    dispatcher.subscribe(sub)
    await dispatcher.dispatch("request.completed", {})
    assert dispatcher.delivery_history() == []
