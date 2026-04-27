from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import pytest

from soc.worker import TaskWorker


@pytest.mark.asyncio
async def test_worker_runs_jobs_in_order() -> None:
    worker = TaskWorker()
    await worker.start()
    completed: list[int] = []

    async def make_job(n: int) -> Callable[[], Awaitable[None]]:
        async def job() -> None:
            await asyncio.sleep(0.01)
            completed.append(n)
        return job

    for i in range(3):
        await worker.submit(await make_job(i))

    for _ in range(50):
        if completed == [0, 1, 2]:
            break
        await asyncio.sleep(0.02)
    await worker.stop()
    assert completed == [0, 1, 2]


@pytest.mark.asyncio
async def test_worker_continues_after_failing_job() -> None:
    worker = TaskWorker()
    await worker.start()
    completed: list[str] = []

    async def good() -> None:
        completed.append("ok")

    async def bad() -> None:
        raise RuntimeError("boom")

    await worker.submit(bad)
    await worker.submit(good)
    for _ in range(50):
        if "ok" in completed:
            break
        await asyncio.sleep(0.02)
    await worker.stop()
    assert "ok" in completed
