"""Placeholder tests for modules without dedicated coverage yet."""

from __future__ import annotations

import pytest


@pytest.mark.skip(reason="TODO: add tests for metrics_server standalone entrypoint")
def test_metrics_server() -> None:
    import strata.metrics_server  # noqa: F401


@pytest.mark.skip(reason="TODO: add tests for legacy job scripts")
def test_jobs_router_retrain() -> None:
    import strata.jobs.router_retrain  # noqa: F401


@pytest.mark.skip(reason="TODO: add tests for L2 migration job")
def test_jobs_l2_migrate() -> None:
    import strata.jobs.l2_migrate  # noqa: F401
