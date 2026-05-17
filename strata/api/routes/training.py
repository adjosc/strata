"""Training job API endpoints."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from strata.api.deps import get_job_queue
from strata.api.types import JsonDict
from strata.auth.deps import get_audit_logger, require_editor
from strata.auth.identity import Principal
from strata.jobs.queue import InMemoryQueue, Job, JobStatus

router = APIRouter(prefix="/api/training", tags=["training"])


class TriageTrainingBody(BaseModel):
    targets: list[Literal["intent", "complexity", "risk", "all"]] = Field(default=["all"])
    data_paths: list[str] = Field(default_factory=lambda: ["eval-data/training/triage_bootstrap.jsonl"])
    version: str = "v1"
    output: str | None = None
    feedback: str | None = "data/router_feedback.jsonl"
    promote: bool = True


@router.post("/triage")
async def enqueue_triage_training(
    body: TriageTrainingBody,
    principal: Principal = Depends(require_editor),
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    from strata.api.deps import get_config

    cfg = get_config()
    output = body.output or cfg.triage_model_dir
    target = body.targets[0] if len(body.targets) == 1 else "all"
    if "all" in body.targets:
        target = "all"
    payload: dict[str, Any] = {
        "target": target,
        "data_paths": body.data_paths,
        "version": body.version,
        "output": output,
        "feedback": body.feedback,
        "promote": body.promote,
    }
    job = Job(job_type="training.triage", payload=payload)
    job_id = await queue.enqueue(job)
    get_audit_logger().log_principal(
        principal,
        "enqueue_triage_training",
        resource={"job_id": job_id, "target": target, "version": body.version},
    )
    return {"job_id": job_id, "status": JobStatus.PENDING, "job_type": "training.triage"}


@router.get("/jobs/{job_id}")
async def get_training_job(
    job_id: str,
    principal: Principal = Depends(require_editor),
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    job = await queue.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job": {
            "id": job.id,
            "job_type": job.job_type,
            "status": job.status,
            "result": job.result,
            "error": job.error,
            "attempts": job.attempts,
            "created_at": job.created_at,
            "completed_at": job.completed_at,
        },
    }
