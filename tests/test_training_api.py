"""Training API, metrics timeseries, and eval run tests."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("STRATA_API_DEV", "true")

from strata.api.server import app  # noqa: E402

WRITE_HEADERS = {"X-API-Key": "strata-write-key"}


@pytest.fixture
def trace_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    traces = tmp_path / "traces.jsonl"
    rows = [
        {
            "trace_id": "t1",
            "timestamp": "2026-05-16T10:00:00+00:00",
            "tier_used": "PLAYBOOK",
            "latency_ms": 10,
            "cost_dollars": 0.001,
            "outcome": "ok",
        },
        {
            "trace_id": "t2",
            "timestamp": "2026-05-16T11:00:00+00:00",
            "tier_used": "FULL_LLM",
            "latency_ms": 200,
            "cost_dollars": 0.02,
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


def test_metrics_timeseries(trace_file: Path) -> None:
    with TestClient(app) as client:
        resp = client.get("/api/metrics/timeseries", params={"window": "24h", "bucket": "1h"})
        assert resp.status_code == 200
        body = resp.json()
        assert "series" in body
        assert isinstance(body["series"], list)


@pytest.mark.asyncio
async def test_training_triage_handler(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from strata.jobs.handlers import TriageTrainingHandler

    monkeypatch.setattr(
        "strata.training.triage.train.run_triage_training",
        lambda *a, **k: __import__(
            "strata.training.triage.train", fromlist=["TrainingRunResult"]
        ).TrainingRunResult(
            target="intent",
            version="v1",
            output=str(tmp_path),
            models={"intent": {"metrics": {"accuracy": 1.0}}},
        ),
    )
    handler = TriageTrainingHandler()
    result = await handler.handle({"target": "intent", "data_paths": [], "output": str(tmp_path)})
    assert result["status"] == "completed"


def test_training_validate_and_jobs(tmp_path: Path) -> None:
    csv_path = Path(__file__).parent / "fixtures" / "triage_sample.csv"
    body = {
        "family": "triage",
        "model_name": "all",
        "data_sources": [
            {
                "type": "csv",
                "path": str(csv_path),
                "column_map": {"text": "text", "intent": "intent"},
            },
        ],
        "version": "v-test",
        "feedback_path": None,
    }
    with TestClient(app) as client:
        adapters = client.get("/api/training/adapters", headers=WRITE_HEADERS)
        assert adapters.status_code == 200
        assert any(a["type"] == "csv" for a in adapters.json()["adapters"])

        validate = client.post("/api/training/validate", headers=WRITE_HEADERS, json=body)
        assert validate.status_code == 200
        assert validate.json()["sample_count"] == 8

        job = client.post("/api/training/jobs", headers=WRITE_HEADERS, json=body)
        assert job.status_code == 200
        assert "job_id" in job.json()


def test_training_triage_enqueue(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    model_dir = tmp_path / "models"

    def _load(path: str | None = None) -> object:
        from strata.config import StrataConfig

        return StrataConfig(triage_model_dir=str(model_dir), trace_store_path=str(tmp_path / "t.jsonl"))

    from strata.api.deps import get_config, get_model_registry
    from strata.training.triage.registry import ModelRegistry

    monkeypatch.setattr("strata.api.deps.load_config", _load)
    app.dependency_overrides[get_config] = _load  # type: ignore[misc]
    app.dependency_overrides[get_model_registry] = lambda: ModelRegistry(model_dir)
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/training/triage",
                headers=WRITE_HEADERS,
                json={"targets": ["intent"], "version": "test-v1"},
            )
            assert resp.status_code == 200
            assert "job_id" in resp.json()
    finally:
        app.dependency_overrides.clear()


def test_model_metrics_endpoint(tmp_path: Path) -> None:
    from strata.api.deps import get_unified_registry
    from strata.training.core.registry import UnifiedModelMetadata, UnifiedModelRegistry

    reg = UnifiedModelRegistry(tmp_path / "models")
    reg.register(
        UnifiedModelMetadata(
            family="triage",
            name="intent",
            version="v1",
            training_data_hash="abc",
            metrics={"accuracy": 0.9},
        ),
        {"model": "stub"},
    )
    app.dependency_overrides[get_unified_registry] = lambda: reg
    try:
        with TestClient(app) as client:
            resp = client.get("/api/models/intent/v1/metrics?family=triage")
            assert resp.status_code == 200
            assert resp.json()["metrics"]["accuracy"] == 0.9
    finally:
        app.dependency_overrides.clear()


def test_eval_run_enqueue() -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/api/eval/run",
            headers=WRITE_HEADERS,
            json={"dataset": "eval-data/golden"},
        )
        assert resp.status_code == 200
        assert "run_id" in resp.json()


def test_lora_trainer_stub(tmp_path: Path) -> None:
    from strata.training.distillation.trainer import LoRATrainer

    meta = LoRATrainer().train([{"input": "hi", "response": "hello"}], str(tmp_path / "lora"))
    assert meta["backend"] == "lora"
    assert "status" in meta
