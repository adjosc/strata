"""FastAPI dashboard server."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from strata.api.deps import get_job_worker, get_resilience
from strata.api.routes import (
    admin,
    agent,
    cost,
    drift,
    eval,
    jobs_route,
    metrics,
    models,
    playbooks,
    policies,
    shadow,
    slo,
    traces,
    training,
    webhooks_route,
    websocket,
)
from strata.api.schemas import HealthResponse, ReadinessResponse
from strata.api.types import JsonDict
from strata.auth.middleware import AuthMiddleware
from strata.config import load_config
from strata.paths import STRATA_CONFIG_PATH
from strata.jobs.config_reload import reload_config as hot_reload_config


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    worker = get_job_worker()
    await worker.start()
    yield
    await worker.stop()


app = FastAPI(
    title="Strata Dashboard API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

_origins = os.environ.get("STRATA_CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(AuthMiddleware)

app.include_router(agent.router)
app.include_router(jobs_route.router)
app.include_router(webhooks_route.router)
app.include_router(traces.router)
app.include_router(metrics.router)
app.include_router(models.router)
app.include_router(training.router)
app.include_router(policies.router)
app.include_router(playbooks.router)
app.include_router(eval.router)
app.include_router(shadow.router)
app.include_router(drift.router)
app.include_router(cost.router)
app.include_router(slo.router)
app.include_router(admin.router)
app.include_router(websocket.router)


@app.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/degradedz")
async def degradedz() -> JsonDict:
    try:
        coord = get_resilience()
        return coord.degraded_status()
    except Exception:
        return {"circuit_breakers": [], "bulkheads": []}


@app.post("/api/admin/config/reload")
async def config_reload() -> JsonDict:
    return hot_reload_config()


@app.get("/readyz", response_model=ReadinessResponse)
async def readyz() -> ReadinessResponse:
    checks: dict[str, str] = {}
    cfg = load_config(STRATA_CONFIG_PATH)
    trace_path = Path(cfg.trace_store_path)
    checks["trace_store"] = "ok" if trace_path.parent.exists() else "missing_parent"
    checks["config"] = "ok"
    status = "ready" if all(v == "ok" for v in checks.values()) else "degraded"
    return ReadinessResponse(status=status, checks=checks)


def create_app() -> FastAPI:
    return app
