"""Eval harness API endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from strata.api.deps import get_job_queue
from strata.api.eval_runs import get_eval_run, list_eval_runs, store_eval_run
from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, get_principal, require_editor
from strata.auth.identity import Principal
from strata.jobs.queue import InMemoryQueue, Job, JobStatus

router = APIRouter(prefix="/api/eval", tags=["eval"])

GOLDEN_DIR = Path("eval-data/golden")


class EvalRunBody(BaseModel):
    dataset: str = "eval-data/golden"
    tags: list[str] = Field(default_factory=list)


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


@router.post("/run")
async def run_eval(
    body: EvalRunBody,
    principal: Principal = Depends(require_editor),
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    run_id = str(uuid.uuid4())
    job = Job(
        job_type="eval.run",
        payload={"dataset": body.dataset, "run_id": run_id, "tags": body.tags},
    )
    job_id = await queue.enqueue(job)
    store_eval_run(run_id, {"run_id": run_id, "status": "pending", "job_id": job_id})
    get_audit_logger().log_principal(
        principal,
        "enqueue_eval_run",
        resource={"run_id": run_id, "dataset": body.dataset},
    )
    return {"run_id": run_id, "job_id": job_id, "status": JobStatus.PENDING}


@router.get("/runs")
async def list_runs(
    limit: int = Query(20, ge=1, le=100),
    principal: Principal = Depends(get_principal),
) -> JsonDict:
    return {"runs": list_eval_runs(limit)}


@router.get("/runs/{run_id}")
async def get_run(
    run_id: str,
    principal: Principal = Depends(get_principal),
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    run = get_eval_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    job_id = run.get("job_id")
    if job_id:
        job = await queue.get(str(job_id))
        if job and job.status == JobStatus.COMPLETED and job.result:
            run = {**run, **job.result, "status": "completed"}
        elif job:
            run = {**run, "status": str(job.status), "error": job.error}
    return {"run": run}
