"""Model registry endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from strata.api.deps import get_model_registry
from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, get_principal, require_permission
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


@router.get("/{name}/{version}/metrics")
async def model_metrics(
    name: str,
    version: str,
    principal: Principal = Depends(get_principal),
    registry: ModelRegistry = Depends(get_model_registry),
) -> JsonDict:
    versions = registry.list_versions(name)
    matched = [v for v in versions if v.version == version]
    if not matched:
        raise HTTPException(status_code=404, detail="Model not found")
    meta = matched[0]
    return {
        "name": name,
        "version": version,
        "metrics": meta.metrics,
        "training_data_hash": meta.training_data_hash,
        "timestamp": meta.timestamp,
        "production": meta.production,
        "calibration": meta.calibration,
    }


@router.get("/{name}/{version}/download")
async def download_model_artifact(
    name: str,
    version: str,
    principal: Principal = Depends(get_principal),
    registry: ModelRegistry = Depends(get_model_registry),
) -> FileResponse:
    path = Path(registry._root) / name / version / "model.json"  # noqa: SLF001
    if not path.exists():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return FileResponse(path, filename=f"{name}-{version}-model.json", media_type="application/json")


@router.post("/{name}/{version}/promote")
async def promote_model(
    name: str,
    version: str,
    principal: Principal = Depends(require_permission("models:promote")),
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
