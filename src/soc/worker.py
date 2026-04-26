from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import structlog

log = structlog.get_logger(__name__)


class TaskWorker:
    """In-process async task queue. One worker, FIFO."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[Callable[[], Awaitable[None]]] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="soc-task-worker")
        log.info("worker.started")

    async def stop(self) -> None:
        self._stopping.set()
        await self._queue.put(self._noop)
        if self._task:
            await self._task
        log.info("worker.stopped")

    async def submit(self, job: Callable[[], Awaitable[None]]) -> None:
        await self._queue.put(job)

    async def _noop(self) -> None:
        return None

    async def _run(self) -> None:
        while not self._stopping.is_set():
            job = await self._queue.get()
            try:
                await job()
            except Exception:
                log.exception("worker.job_failed")
            finally:
                self._queue.task_done()
