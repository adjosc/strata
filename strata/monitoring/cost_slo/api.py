"""Dashboard API endpoints for cost and SLO (aiohttp)."""

from __future__ import annotations

from typing import Any

from aiohttp import web

from strata.monitoring.cost_slo.anomalies import AnomalyDetector
from strata.monitoring.cost_slo.budgets import BudgetTracker
from strata.monitoring.cost_slo.forecasting import CostForecaster
from strata.monitoring.cost_slo.slo import SLOTracker
from strata.monitoring.trace_store import TraceStore


def create_cost_slo_app(
    *,
    budget_tracker: BudgetTracker | None = None,
    slo_tracker: SLOTracker | None = None,
    trace_store: TraceStore | None = None,
) -> web.Application:
    """Create aiohttp app with cost/SLO dashboard routes."""
    budgets = budget_tracker or BudgetTracker()
    slo = slo_tracker or SLOTracker()
    traces = trace_store or TraceStore()
    forecaster = CostForecaster(monthly_budget=budgets.defaults.get("monthly_per_tenant", 1000.0))
    detector = AnomalyDetector()

    async def cost_current(_request: web.Request) -> web.Response:
        state = budgets._state  # noqa: SLF001
        return web.json_response({k: v.spent for k, v in state.items()})

    async def cost_forecast(_request: web.Request) -> web.Response:
        samples = traces.read_all()
        forecast = forecaster.forecast(samples)
        return web.json_response(forecast.__dict__)

    async def cost_by_dimension(_request: web.Request) -> web.Response:
        samples = traces.read_all()
        by_tier: dict[str, float] = {}
        for row in samples:
            tier = str(row.get("tier_used", "unknown"))
            by_tier[tier] = by_tier.get(tier, 0.0) + float(row.get("cost_dollars", 0.0))
        return web.json_response({"by_tier": by_tier})

    async def slo_status(_request: web.Request) -> web.Response:
        statuses = slo.evaluate()
        return web.json_response([s.model_dump() for s in statuses])

    async def slo_burn_rate(_request: web.Request) -> web.Response:
        alerts = slo.burn_rate_alerts()
        return web.json_response({"alerts": alerts})

    async def anomalies_recent(_request: web.Request) -> web.Response:
        samples = traces.read_all()
        costs = [float(r.get("cost_dollars", 0)) for r in samples[-200:]]
        lats = [float(r.get("latency_ms", 0)) for r in samples[-200:]]
        found: list[dict[str, Any]] = []
        for metric, series in [("cost", costs), ("latency", lats)]:
            for anomaly in detector.detect(metric, series):
                found.append(anomaly.__dict__)
        return web.json_response({"anomalies": found})

    app = web.Application()
    app.router.add_get("/api/cost/current", cost_current)
    app.router.add_get("/api/cost/forecast", cost_forecast)
    app.router.add_get("/api/cost/by_dimension", cost_by_dimension)
    app.router.add_get("/api/slo/status", slo_status)
    app.router.add_get("/api/slo/burn_rate", slo_burn_rate)
    app.router.add_get("/api/anomalies/recent", anomalies_recent)
    return app


def main() -> None:
    from aiohttp import web

    app = create_cost_slo_app()
    web.run_app(app, host="127.0.0.1", port=9091)


if __name__ == "__main__":
    main()
