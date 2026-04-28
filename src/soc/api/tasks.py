from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker

from soc.api.dependencies import get_llm, get_settings_dep, get_worker
from soc.config import Settings
from soc.identity.session import get_current_user, get_session_factory, require_role
from soc.llm.types import LLMClient
from soc.orchestrator import OrchestratorContext, run_task
from soc.store.models import ControlRun, Run, Task, User
from soc.store.seed import list_control_families, list_policies
from soc.worker import TaskWorker

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


class SubmitTaskRequest(BaseModel):
    policy_id: str = Field(min_length=1)
    control_ids: list[str] = Field(min_length=1)


class TaskOut(BaseModel):
    id: str
    policy_id: str
    control_ids: list[str]
    status: str
    submitted_by: str
    created_at: str


class ControlRunOut(BaseModel):
    control_id: str
    status: str
    iterations_used: int
    tokens_used: int
    has_note: bool
    error: str | None


class TaskStatusOut(TaskOut):
    control_runs: list[ControlRunOut]


class CatalogOut(BaseModel):
    policies: list[str]
    control_families: list[str]


@router.get("/catalog", response_model=CatalogOut)
def catalog(
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> CatalogOut:
    return CatalogOut(
        policies=list_policies(settings),
        control_families=list_control_families(settings),
    )


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def submit_task(
    request: Request,
    payload: Annotated[SubmitTaskRequest, Body()],
    user: Annotated[User, Depends(require_role("operator"))],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    llm: Annotated[LLMClient, Depends(get_llm)],
    worker: Annotated[TaskWorker, Depends(get_worker)],
) -> TaskOut:
    if payload.policy_id not in list_policies(settings):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Unknown policy_id")
    valid_families = set(list_control_families(settings))
    for cid in payload.control_ids:
        fam = cid.split("-")[0]
        if fam not in valid_families:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown control family for id {cid!r}",
            )

    db = factory()
    try:
        task = Task(
            policy_id=payload.policy_id,
            control_ids=payload.control_ids,
            submitted_by_user_id=user.id,
            status="pending",
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        out = TaskOut(
            id=task.id,
            policy_id=task.policy_id,
            control_ids=list(task.control_ids),
            status=task.status,
            submitted_by=user.username,
            created_at=task.created_at.isoformat(),
        )
        task_id = task.id
    finally:
        db.close()

    async def job() -> None:
        ctx = OrchestratorContext(settings=settings, llm=llm)

        def _run() -> None:
            s = factory()
            try:
                t = s.get(Task, task_id)
                if t is None:
                    return
                run_task(db=s, task=t, ctx=ctx)
            finally:
                s.close()

        await asyncio.to_thread(_run)

    await worker.submit(job)
    return out


@router.get("/{task_id}", response_model=TaskStatusOut)
def get_task(
    task_id: str,
    user: Annotated[User, Depends(get_current_user)],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> TaskStatusOut:
    db = factory()
    try:
        task = db.get(Task, task_id)
        if task is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown task")
        submitter = db.get(User, task.submitted_by_user_id)
        run = db.query(Run).filter(Run.task_id == task.id).order_by(Run.id.desc()).first()
        crs: list[ControlRun] = []
        if run is not None:
            crs = list(db.query(ControlRun).filter(ControlRun.run_id == run.id).all())
        return TaskStatusOut(
            id=task.id,
            policy_id=task.policy_id,
            control_ids=list(task.control_ids),
            status=task.status,
            submitted_by=submitter.username if submitter else "?",
            created_at=task.created_at.isoformat(),
            control_runs=[
                ControlRunOut(
                    control_id=cr.control_id,
                    status=cr.status,
                    iterations_used=cr.iterations_used,
                    tokens_used=cr.tokens_used,
                    has_note=cr.draft_note_json is not None,
                    error=cr.error,
                )
                for cr in crs
            ],
        )
    finally:
        db.close()
