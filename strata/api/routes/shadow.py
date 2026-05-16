"""Shadow mode comparison endpoints."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query

from strata.api.deps import paginate
from strata.api.types import JsonDict
from strata.auth.deps import get_principal
from strata.auth.identity import Principal

router = APIRouter(prefix="/api/shadow", tags=["shadow"])

SHADOW_DIR = Path("data/shadow")


@router.get("/runs")
async def list_shadow_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    principal: Principal = Depends(get_principal),
) -> JsonDict:
    SHADOW_DIR.mkdir(parents=True, exist_ok=True)
    runs = []
    for path in sorted(SHADOW_DIR.glob("*.jsonl"), reverse=True):
        runs.append({"run_id": path.stem, "path": str(path)})
    return paginate(runs, page=page, page_size=page_size).model_dump()


@router.get("/runs/{run_id}")
async def get_shadow_run(
    run_id: str,
    principal: Principal = Depends(get_principal),
) -> JsonDict:
    path = SHADOW_DIR / f"{run_id}.jsonl"
    if not path.exists():
        return {"run_id": run_id, "comparisons": []}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {"run_id": run_id, "comparisons": rows}
