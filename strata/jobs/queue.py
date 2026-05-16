"""Job queue abstraction."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class Job:
    job_type: str
    payload: dict[str, Any]
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: JobStatus = JobStatus.PENDING
    attempts: int = 0
    max_attempts: int = 3
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    started_at: str | None = None
    completed_at: str | None = None
    result: Any | None = None
    error: str | None = None


JobId = str


class JobBackend(Protocol):
    async def enqueue(self, job: Job) -> JobId: ...
    async def dequeue(self, timeout: float) -> Job | None: ...
    async def complete(self, job_id: JobId, result: Any) -> None: ...
    async def fail(self, job_id: JobId, error: str, *, retry: bool) -> None: ...
    async def status(self, job_id: JobId) -> JobStatus: ...
    async def get(self, job_id: JobId) -> Job | None: ...
    async def list_jobs(self, limit: int = 50) -> list[Job]: ...


class InMemoryQueue:
    """Single-process queue for dev/test."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._queue: asyncio.Queue[str] = asyncio.Queue()

    async def enqueue(self, job: Job) -> JobId:
        self._jobs[job.id] = job
        await self._queue.put(job.id)
        return job.id

    async def dequeue(self, timeout: float) -> Job | None:
        try:
            job_id = await asyncio.wait_for(self._queue.get(), timeout=timeout)
        except TimeoutError:
            return None
        job = self._jobs.get(job_id)
        if job is None:
            return None
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(UTC).isoformat()
        job.attempts += 1
        return job

    async def complete(self, job_id: JobId, result: Any) -> None:
        job = self._jobs[job_id]
        job.status = JobStatus.COMPLETED
        job.result = result
        job.completed_at = datetime.now(UTC).isoformat()

    async def fail(self, job_id: JobId, error: str, *, retry: bool) -> None:
        job = self._jobs[job_id]
        job.error = error
        if retry and job.attempts < job.max_attempts:
            job.status = JobStatus.RETRYING
            await self._queue.put(job_id)
        else:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.now(UTC).isoformat()

    async def status(self, job_id: JobId) -> JobStatus:
        return self._jobs[job_id].status

    async def get(self, job_id: JobId) -> Job | None:
        return self._jobs.get(job_id)

    async def list_jobs(self, limit: int = 50) -> list[Job]:
        jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
        return jobs[:limit]
