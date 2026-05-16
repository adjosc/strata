"""Job queue and schedule API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from strata.api.deps import get_job_queue, get_scheduler
from strata.api.types import JsonDict
from strata.auth.authorization import AuthorizationService
from strata.auth.identity import Principal, PrincipalType, Role
from strata.jobs.queue import InMemoryQueue, Job, JobStatus
from strata.jobs.scheduler import JobScheduler

router = APIRouter(tags=["jobs"])
_authz = AuthorizationService()


class EnqueueBody(BaseModel):
    job_type: str
    payload: dict[str, Any] = {}


def _principal(request: Request) -> Principal:
    p: Principal | None = getattr(request.state, "principal", None)
    if p is None:
        return Principal(id="anon", type=PrincipalType.ANONYMOUS, roles=[Role.VIEWER])
    return p


@router.get("/api/jobs")
async def list_jobs(
    request: Request,
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    _authz.require(_principal(request), "jobs:read")
    jobs = await queue.list_jobs()
    return {
        "jobs": [
            {
                "id": j.id,
                "job_type": j.job_type,
                "status": j.status,
                "attempts": j.attempts,
                "created_at": j.created_at,
            }
            for j in jobs
        ],
    }


@router.get("/api/jobs/{job_id}")
async def get_job(
    job_id: str,
    request: Request,
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    _authz.require(_principal(request), "jobs:read")
    job = await queue.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job": job.__dict__}


@router.post("/api/jobs")
async def enqueue_job(
    body: EnqueueBody,
    request: Request,
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    _authz.require(_principal(request), "jobs:write")
    job = Job(job_type=body.job_type, payload=body.payload)
    job_id = await queue.enqueue(job)
    return {"job_id": job_id, "status": JobStatus.PENDING}


@router.delete("/api/jobs/{job_id}")
async def cancel_job(
    job_id: str,
    request: Request,
    queue: InMemoryQueue = Depends(get_job_queue),
) -> JsonDict:
    _authz.require(_principal(request), "jobs:write")
    job = await queue.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Not found")
    if job.status != JobStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending jobs can be cancelled")
    await queue.fail(job_id, "cancelled", retry=False)
    return {"status": "cancelled"}


@router.get("/api/schedules")
async def list_schedules(
    request: Request,
    scheduler: JobScheduler = Depends(get_scheduler),
) -> JsonDict:
    _authz.require(_principal(request), "jobs:read")
    return {"schedules": scheduler.next_descriptions()}
