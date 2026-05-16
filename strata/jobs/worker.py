"""Job worker polling the queue."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from strata.jobs.queue import InMemoryQueue, JobBackend
from strata.jobs.registry import JobRegistry


@dataclass
class JobWorker:
    queue: JobBackend
    registry: JobRegistry
    concurrency: int = 2
    _running: bool = field(default=False, init=False)
    _tasks: list[asyncio.Task[None]] = field(default_factory=list, init=False)

    async def start(self) -> None:
        self._running = True
        for _ in range(self.concurrency):
            self._tasks.append(asyncio.create_task(self._loop()))

    async def stop(self) -> None:
        self._running = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

    async def _loop(self) -> None:
        while self._running:
            job = await self.queue.dequeue(timeout=1.0)
            if job is None:
                continue
            handler = self.registry.get(job.job_type)
            if handler is None:
                await self.queue.fail(job.id, f"Unknown job type: {job.job_type}", retry=False)
                continue
            try:
                result = await handler.handle(job.payload)
                await self.queue.complete(job.id, result)
            except Exception as exc:
                await self.queue.fail(job.id, str(exc), retry=True)
