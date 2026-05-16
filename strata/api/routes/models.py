"""Model registry endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from strata.api.deps import get_model_registry
from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, get_principal, require_editor
from strata.auth.identity import Principal
from strata.training.triage.registry import ModelRegistry

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("")
async def list_models(
    principal: Principal = Depends(get_principal),
    registry: ModelRegistry = Depends(get_model_registry),
) -> JsonDict:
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
    principal: Principal = Depends(require_editor),
    registry: ModelRegistry = Depends(get_model_registry),
) -> JsonDict:
    try:
        registry.promote(name, version)
    except (FileNotFoundError, KeyError):
        raise HTTPException(status_code=404, detail="Model not found") from None
    get_audit_logger().log_principal(
        principal,
        "promote_model",
        resource={"name": name, "version": version},
    )
    return {"status": "promoted", "name": name, "version": version}
