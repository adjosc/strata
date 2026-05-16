"""Model registry endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from strata.api.auth import AuthContext, get_auth_context, log_audit, require_write
from strata.api.deps import get_model_registry
from strata.training.triage.registry import ModelRegistry

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("")
async def list_models(
    auth: AuthContext = Depends(get_auth_context),
    registry: ModelRegistry = Depends(get_model_registry),
) -> dict:
    index = registry._index  # noqa: SLF001
    return {
        "models": {
            name: [m.model_dump() for m in versions]
            for name, versions in index.items()
        },
    }


@router.post("/{name}/{version}/promote")
async def promote_model(
    name: str,
    version: str,
    auth: AuthContext = Depends(require_write),
    registry: ModelRegistry = Depends(get_model_registry),
) -> dict:
    try:
        registry.promote(name, version)
    except (FileNotFoundError, KeyError):
        raise HTTPException(status_code=404, detail="Model not found") from None
    log_audit(auth.identity, "promote_model", f"{name}:{version}")
    return {"status": "promoted", "name": name, "version": version}
