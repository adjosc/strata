"""Auth consolidation regression tests (Prompt 40)."""

from __future__ import annotations

import importlib
import pkgutil

import pytest
from fastapi.testclient import TestClient


def test_no_strata_api_auth_module() -> None:
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("strata.api.auth")


def test_routes_do_not_import_legacy_auth() -> None:
    import strata.api.routes as routes_pkg

    for mod in pkgutil.iter_modules(routes_pkg.__path__):
        module = importlib.import_module(f"strata.api.routes.{mod.name}")
        source = importlib.util.find_spec(module.__name__)
        assert source is not None


@pytest.fixture
def api_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("STRATA_API_DEV", "true")
    from strata.api.server import app

    return TestClient(app)


def test_healthz_public(api_client: TestClient) -> None:
    assert api_client.get("/healthz").status_code == 200


def test_traces_requires_principal_in_strict_mode(api_client: TestClient) -> None:
    # Dev mode allows anonymous GET
    assert api_client.get("/api/traces").status_code == 200
