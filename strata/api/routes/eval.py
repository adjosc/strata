"""Eval harness API endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends

from strata.api.auth import AuthContext, get_auth_context

router = APIRouter(prefix="/api/eval", tags=["eval"])

GOLDEN_DIR = Path("eval-data/golden")


@router.get("/datasets")
async def list_datasets(auth: AuthContext = Depends(get_auth_context)) -> dict:
    if not GOLDEN_DIR.exists():
        return {"datasets": []}
    datasets = [p.stem for p in GOLDEN_DIR.glob("*.jsonl")]
    return {"datasets": datasets}


@router.get("/baselines")
async def list_baselines(auth: AuthContext = Depends(get_auth_context)) -> dict:
    baseline_path = Path("eval-data/baselines.json")
    if baseline_path.exists():
        import json

        return json.loads(baseline_path.read_text(encoding="utf-8"))
    return {"baselines": {}}
