"""Tests for metrics_server (Prompt 37 backfill)."""

from __future__ import annotations

import pytest
from aiohttp.test_utils import TestClient, TestServer

from strata.metrics_server import create_app
from strata.observability import metrics


@pytest.mark.asyncio
async def test_metrics_endpoint() -> None:
    metrics.inc_request("PLAYBOOK", "greeting", "success")
    app = create_app()
    server = TestServer(app)
    await server.start_server()
    client = TestClient(server)
    async with client.get("/metrics") as resp:
        assert resp.status == 200
        body = await resp.text()
        assert "strata_request_count" in body
    await server.close()
