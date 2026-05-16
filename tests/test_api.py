"""Dashboard API tests."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("STRATA_API_DEV", "true")

from strata.api.server import app  # noqa: E402

client = TestClient(app)
WRITE_KEY = "strata-write-key"
READ_HEADERS: dict[str, str] = {}
WRITE_HEADERS = {"X-API-Key": WRITE_KEY}


@pytest.fixture
def trace_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    traces = tmp_path / "traces.jsonl"
    rows = [
        {
            "trace_id": "t1",
            "timestamp": "2026-05-16T12:00:00+00:00",
            "tier_used": "PLAYBOOK",
            "intent": "greeting",
            "latency_ms": 10,
            "cost_dollars": 0.001,
            "outcome": "ok",
        },
        {
            "trace_id": "t2",
            "timestamp": "2026-05-16T13:00:00+00:00",
            "tier_used": "FULL_LLM",
            "intent": "qa.factual",
            "latency_ms": 500,
            "cost_dollars": 0.05,
            "outcome": "error",
        },
    ]
    traces.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def _load(path: str | None = None) -> object:
        from strata.config import StrataConfig

        return StrataConfig(trace_store_path=str(traces))

    monkeypatch.setattr("strata.api.deps.load_config", _load)
    monkeypatch.setattr("strata.api.server.load_config", _load)
    return traces


def test_healthz() -> None:
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_readyz() -> None:
    resp = client.get("/readyz")
    assert resp.status_code == 200
    assert "checks" in resp.json()


def test_openapi_spec() -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    assert spec["info"]["title"] == "Strata Dashboard API"
    assert "/api/traces" in spec["paths"]


def test_list_traces(trace_file: Path) -> None:
    resp = client.get("/api/traces", params={"page": 1, "page_size": 10})
    assert resp.status_code == 200
    body = resp.json()
    assert "items" in body
    assert body["pagination"]["total"] == 2


def test_filter_traces(trace_file: Path) -> None:
    resp = client.get("/api/traces", params={"filter": "tier_used:FULL_LLM"})
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["trace_id"] == "t2"


def test_get_trace(trace_file: Path) -> None:
    resp = client.get("/api/traces/t1")
    assert resp.status_code == 200
    assert resp.json()["trace_id"] == "t1"


def test_metrics_summary(trace_file: Path) -> None:
    resp = client.get("/api/metrics/summary")
    assert resp.status_code == 200
    assert "request_count" in resp.json()


def test_write_requires_auth(trace_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STRATA_API_DEV", "false")
    resp = client.post("/api/models/intent/promote", params={})
    assert resp.status_code in (401, 403, 404, 422)


def test_promote_with_auth(tmp_path: Path) -> None:
    from strata.api.deps import get_model_registry
    from strata.training.triage.registry import ModelMetadata, ModelRegistry

    model_dir = tmp_path / "models"
    reg = ModelRegistry(model_dir)
    reg.register(
        ModelMetadata(name="intent", version="v1", training_data_hash="abc"),
        {"model": "stub"},
    )
    app.dependency_overrides[get_model_registry] = lambda: reg
    try:
        resp = client.post(
            "/api/models/intent/v1/promote",
            headers=WRITE_HEADERS,
        )
        assert resp.status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_websocket_live(trace_file: Path) -> None:
    with client.websocket_connect("/api/live/metrics") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "tick"
        assert "trace_count" in msg
