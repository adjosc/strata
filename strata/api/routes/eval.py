"""Eval harness API endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends

from strata.api.types import JsonDict
from strata.auth.deps import get_principal
from strata.auth.identity import Principal

router = APIRouter(prefix="/api/eval", tags=["eval"])

GOLDEN_DIR = Path("eval-data/golden")


@router.get("/datasets")
async def list_datasets(principal: Principal = Depends(get_principal)) -> JsonDict:
    if not GOLDEN_DIR.exists():
        return {"datasets": []}
    datasets = [p.stem for p in GOLDEN_DIR.glob("*.jsonl")]
    return {"datasets": datasets}


@router.get("/baselines")
async def list_baselines(principal: Principal = Depends(get_principal)) -> JsonDict:
    baseline_dir = Path("eval-data/baselines")
    if not baseline_dir.exists():
        return {"baselines": []}
    return {"baselines": [p.name for p in sorted(baseline_dir.glob("*.json"))]}
