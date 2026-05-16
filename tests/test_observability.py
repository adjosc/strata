"""Tests for observability spans and metrics."""

from __future__ import annotations

from strata.observability import metrics, span


async def test_span_emits_attributes() -> None:
    async with span("test.span", key="value") as active:
        assert active.name == "test.span"
        assert active.attributes["key"] == "value"
    assert active.duration_ms >= 0


async def test_metrics_increment() -> None:
    metrics.request_count.clear()
    metrics.inc_request("FULL_LLM", "qa.factual", "success")
    metrics.record_cache(hit=True)
    metrics.record_cache(hit=False)
    metrics.inc_escalation("SMALL_LLM", "FULL_LLM")
    metrics.inc_safety_veto("test_rule")
    metrics.inc_cost("FULL_LLM", 0.01)

    text = metrics.prometheus_text()
    assert "strata_request_count" in text
    assert "strata_cache_hit_rate" in text
    assert "strata_escalation_rate" in text
    assert "strata_safety_veto_count" in text
    assert "strata_cost_total" in text


async def test_metrics_endpoint_format() -> None:
    from aiohttp.test_utils import TestClient, TestServer

    from strata.metrics_server import create_app

    app = create_app()
    server = TestServer(app)
    client = TestClient(server)
    await client.start_server()
    try:
        response = await client.get("/metrics")
        assert response.status == 200
        body = await response.text()
        assert "strata_request_count" in body or "strata_cache_hit_rate" in body
    finally:
        await client.close()
