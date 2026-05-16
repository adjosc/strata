"""Simple Prometheus metrics HTTP server."""

from __future__ import annotations

from aiohttp import web

from strata.observability import metrics


async def metrics_handler(_request: web.Request) -> web.Response:
    return web.Response(text=metrics.prometheus_text(), content_type="text/plain")


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/metrics", metrics_handler)
    return app


async def start_metrics_server(host: str = "127.0.0.1", port: int = 9090) -> web.AppRunner:
    """Start the metrics server and return the runner."""
    runner = web.AppRunner(create_app())
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    await site.start()
    return runner
