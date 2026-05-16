"""Cron-style job scheduler."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from strata.jobs.queue import InMemoryQueue, Job, JobBackend


def _parse_cron_field(field: str, value: int, max_val: int) -> bool:
    if field == "*":
        return True
    if field.startswith("*/"):
        step = int(field[2:])
        return value % step == 0
    if "," in field:
        return value in {int(x) for x in field.split(",")}
    return int(field) == value


def cron_matches(expr: str, when: datetime) -> bool:
    """Minimal cron matcher: minute hour dom month dow."""
    parts = expr.split()
    if len(parts) != 5:
        return False
    minute, hour, dom, month, dow = parts
    return (
        _parse_cron_field(minute, when.minute, 59)
        and _parse_cron_field(hour, when.hour, 23)
        and _parse_cron_field(dom, when.day, 31)
        and _parse_cron_field(month, when.month, 12)
        and _parse_cron_field(dow, when.weekday(), 6)
    )


@dataclass
class ScheduledJob:
    schedule: str
    job_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    timezone: str = "UTC"
    catchup: bool = False
    last_run: str | None = None


@dataclass
class JobScheduler:
    schedules: list[ScheduledJob] = field(default_factory=list)
    queue: JobBackend = field(default_factory=InMemoryQueue)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _running: bool = False

    async def tick(self, when: datetime | None = None) -> list[str]:
        now = when or datetime.now(UTC)
        enqueued: list[str] = []
        async with self._lock:
            for sched in self.schedules:
                if cron_matches(sched.schedule, now):
                    job = Job(job_type=sched.job_type, payload=dict(sched.payload))
                    job_id = await self.queue.enqueue(job)
                    sched.last_run = now.isoformat()
                    enqueued.append(job_id)
        return enqueued

    def next_descriptions(self) -> list[dict[str, Any]]:
        return [
            {
                "schedule": s.schedule,
                "job_type": s.job_type,
                "last_run": s.last_run,
            }
            for s in self.schedules
        ]
