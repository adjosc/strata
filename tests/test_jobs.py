"""Job queue and scheduler tests."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from strata.jobs.queue import InMemoryQueue, Job, JobStatus
from strata.jobs.registry import build_default_registry
from strata.jobs.scheduler import JobScheduler, ScheduledJob, cron_matches
from strata.jobs.worker import JobWorker


@pytest.mark.asyncio
async def test_queue_enqueue_dequeue() -> None:
    q = InMemoryQueue()
    job = Job(job_type="drift.check", payload={})
    job_id = await q.enqueue(job)
    dequeued = await q.dequeue(timeout=1.0)
    assert dequeued is not None
    assert dequeued.id == job_id
    await q.complete(job_id, {"ok": True})
    assert await q.status(job_id) == JobStatus.COMPLETED


@pytest.mark.asyncio
async def test_queue_retry() -> None:
    q = InMemoryQueue()
    job = Job(job_type="x", payload={}, max_attempts=2)
    jid = await q.enqueue(job)
    j = await q.dequeue(timeout=1.0)
    assert j is not None
    await q.fail(jid, "err", retry=True)
    assert await q.status(jid) == JobStatus.RETRYING


def test_cron_every_15_minutes() -> None:
    when = datetime(2026, 5, 16, 12, 15, tzinfo=UTC)
    assert cron_matches("*/15 * * * *", when)


@pytest.mark.asyncio
async def test_scheduler_tick() -> None:
    q = InMemoryQueue()
    sched = JobScheduler(
        queue=q,
        schedules=[ScheduledJob(schedule="* * * * *", job_type="eval.continuous")],
    )
    when = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    ids = await sched.tick(when=when)
    assert len(ids) == 1


@pytest.mark.asyncio
async def test_worker_executes_job() -> None:
    q = InMemoryQueue()
    reg = build_default_registry()
    worker = JobWorker(queue=q, registry=reg, concurrency=1)
    await q.enqueue(Job(job_type="drift.check", payload={}))
    await worker.start()
    await asyncio.sleep(0.2)
    await worker.stop()
    jobs = await q.list_jobs()
    assert jobs[0].status == JobStatus.COMPLETED
