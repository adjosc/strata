"""Model registry endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from strata.api.deps import get_model_registry, get_unified_registry
from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, get_principal, require_permission
from strata.auth.identity import Principal
from strata.training.core.registry import UnifiedModelRegistry
from strata.training.triage.registry import ModelRegistry

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("")
async def list_models(
    family: str | None = Query(None),
    principal: Principal = Depends(get_principal),
    registry: ModelRegistry = Depends(get_model_registry),
    unified: UnifiedModelRegistry = Depends(get_unified_registry),
) -> JsonDict:
    unified.sync_triage_legacy()
    if family:
        index = unified.list_all(family)
        return {
            "models": {
                fam: {
                    name: [m.model_dump() for m in versions]
                    for name, versions in names.items()
                }
                for fam, names in index.items()
            },
        }
    triage_index = registry._index  # noqa: SLF001
    all_models = unified.list_all()
    return {
        "models": {
            name: [m.model_dump() for m in versions]
            for name, versions in triage_index.items()
        },
        "families": {
            fam: {
                name: [m.model_dump() for m in versions]
                for name, versions in names.items()
            }
            for fam, names in all_models.items()
        },
    }


@router.get("/{name}/{version}/metrics")
async def model_metrics(
    name: str,
    version: str,
    family: str = Query("triage"),
    principal: Principal = Depends(get_principal),
    unified: UnifiedModelRegistry = Depends(get_unified_registry),
) -> JsonDict:
    try:
        meta, _ = unified.load(family, name, version)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Model not found") from None
    return {
        "family": family,
        "name": name,
        "version": version,
        "metrics": meta.metrics,
        "training_data_hash": meta.training_data_hash,
        "timestamp": meta.timestamp,
        "production": meta.production,
        "modalities_used": meta.modalities_used,
        "calibration": meta.calibration,
    }


@router.get("/{name}/{version}/download")
async def download_model_artifact(
    name: str,
    version: str,
    family: str = Query("triage"),
    principal: Principal = Depends(get_principal),
    unified: UnifiedModelRegistry = Depends(get_unified_registry),
):
    path = Path(unified._root) / family / name / version / "model.json"  # noqa: SLF001
    if not path.exists():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return FileResponse(path, filename=f"{family}-{name}-{version}-model.json", media_type="application/json")


@router.post("/{name}/{version}/promote")
async def promote_model(
    name: str,
    version: str,
    family: str = Query("triage"),
    principal: Principal = Depends(require_permission("models:promote")),
    unified: UnifiedModelRegistry = Depends(get_unified_registry),
) -> JsonDict:
    try:
        unified.promote(family, name, version)
    except (FileNotFoundError, KeyError):
        raise HTTPException(status_code=404, detail="Model not found") from None
    get_audit_logger().log_principal(
        principal,
        "promote_model",
        resource={"family": family, "name": name, "version": version},
    )
    return {"status": "promoted", "family": family, "name": name, "version": version}
