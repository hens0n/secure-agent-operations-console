from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker

from soc.identity.session import get_current_user, get_session_factory, require_role
from soc.store.models import (
    ControlRun,
    Draft,
    PolicyEvent,
    ReviewDecision,
    Run,
    Task,
    ToolCall,
    User,
)

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


class QueueItemOut(BaseModel):
    draft_id: str
    task_id: str
    policy_id: str
    control_ids: list[str]
    status: str
    submitted_by: str
    created_at: str


class ToolCallOut(BaseModel):
    tool_name: str
    args: dict[str, Any]
    result: dict[str, Any] | None
    allowed: bool


class PolicyEventOut(BaseModel):
    kind: str
    detail: dict[str, Any]


class ControlRunDetailOut(BaseModel):
    control_id: str
    status: str
    iterations_used: int
    tokens_used: int
    note: dict[str, Any] | None
    transcript: dict[str, Any] | None
    tool_calls: list[ToolCallOut]
    policy_events: list[PolicyEventOut]
    error: str | None


class DraftDetailOut(BaseModel):
    draft_id: str
    task_id: str
    policy_id: str
    control_ids: list[str]
    status: str
    submitted_by: str
    compiled_markdown: str
    control_runs: list[ControlRunDetailOut]


@router.get("", response_model=list[QueueItemOut])
def list_queue(
    user: Annotated[User, Depends(get_current_user)],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> list[QueueItemOut]:
    db = factory()
    try:
        drafts = (
            db.query(Draft)
            .filter(Draft.status == "awaiting_review")
            .order_by(Draft.created_at.desc())
            .all()
        )
        out: list[QueueItemOut] = []
        for d in drafts:
            run = db.get(Run, d.run_id)
            if run is None:
                continue
            task = db.get(Task, run.task_id)
            if task is None:
                continue
            submitter = db.get(User, task.submitted_by_user_id)
            out.append(
                QueueItemOut(
                    draft_id=d.id,
                    task_id=task.id,
                    policy_id=task.policy_id,
                    control_ids=list(task.control_ids),
                    status=d.status,
                    submitted_by=submitter.username if submitter else "?",
                    created_at=d.created_at.isoformat(),
                )
            )
        return out
    finally:
        db.close()


@router.get("/{draft_id}", response_model=DraftDetailOut)
def get_draft(
    draft_id: str,
    user: Annotated[User, Depends(get_current_user)],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> DraftDetailOut:
    db = factory()
    try:
        draft = db.get(Draft, draft_id)
        if draft is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown draft")
        run = db.get(Run, draft.run_id)
        if run is None:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Draft has no run")
        task = db.get(Task, run.task_id)
        if task is None:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Run has no task")
        submitter = db.get(User, task.submitted_by_user_id)
        crs = list(db.query(ControlRun).filter(ControlRun.run_id == run.id).all())
        cr_out: list[ControlRunDetailOut] = []
        for cr in crs:
            tcs = list(db.query(ToolCall).filter(ToolCall.control_run_id == cr.id).all())
            pes = list(db.query(PolicyEvent).filter(PolicyEvent.control_run_id == cr.id).all())
            cr_out.append(
                ControlRunDetailOut(
                    control_id=cr.control_id,
                    status=cr.status,
                    iterations_used=cr.iterations_used,
                    tokens_used=cr.tokens_used,
                    note=cr.draft_note_json,
                    transcript=cr.transcript_json,
                    tool_calls=[
                        ToolCallOut(
                            tool_name=t.tool_name,
                            args=t.args_json,
                            result=t.result_json,
                            allowed=t.allowed,
                        )
                        for t in tcs
                    ],
                    policy_events=[PolicyEventOut(kind=p.kind, detail=p.detail_json) for p in pes],
                    error=cr.error,
                )
            )
        return DraftDetailOut(
            draft_id=draft.id,
            task_id=task.id,
            policy_id=task.policy_id,
            control_ids=list(task.control_ids),
            status=draft.status,
            submitted_by=submitter.username if submitter else "?",
            compiled_markdown=draft.compiled_markdown,
            control_runs=cr_out,
        )
    finally:
        db.close()


class ApproveOut(BaseModel):
    draft_id: str
    decision: str
    decided_by: str


@router.post("/{draft_id}/approve", response_model=ApproveOut, status_code=status.HTTP_200_OK)
def approve_draft(
    draft_id: str,
    user: Annotated[User, Depends(require_role("reviewer"))],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> ApproveOut:
    db = factory()
    try:
        draft = db.get(Draft, draft_id)
        if draft is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown draft")
        if draft.status != "awaiting_review":
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail=f"Draft is not awaiting review (status={draft.status})",
            )
        draft.status = "approved"
        db.add(
            ReviewDecision(
                draft_id=draft.id,
                decision="approve",
                comment=None,
                edited_markdown=None,
                actor_user_id=user.id,
                actor_role=user.role,
            )
        )
        run = db.get(Run, draft.run_id)
        if run is not None:
            task = db.get(Task, run.task_id)
            if task is not None:
                task.status = "finalized"
        db.commit()
        return ApproveOut(draft_id=draft.id, decision="approve", decided_by=user.username)
    finally:
        db.close()


class ApproveWithEditsRequest(BaseModel):
    edited_markdown: str = Field(min_length=1)


@router.post(
    "/{draft_id}/approve_with_edits", response_model=ApproveOut, status_code=status.HTTP_200_OK
)
def approve_with_edits(
    draft_id: str,
    payload: Annotated[ApproveWithEditsRequest, Body()],
    user: Annotated[User, Depends(require_role("reviewer"))],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> ApproveOut:
    db = factory()
    try:
        draft = db.get(Draft, draft_id)
        if draft is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown draft")
        if draft.status != "awaiting_review":
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail=f"Draft is not awaiting review (status={draft.status})",
            )
        draft.status = "approved"
        db.add(
            ReviewDecision(
                draft_id=draft.id,
                decision="approve_with_edits",
                comment=None,
                edited_markdown=payload.edited_markdown,
                actor_user_id=user.id,
                actor_role=user.role,
            )
        )
        run = db.get(Run, draft.run_id)
        if run is not None:
            task = db.get(Task, run.task_id)
            if task is not None:
                task.status = "finalized"
        db.commit()
        return ApproveOut(
            draft_id=draft.id, decision="approve_with_edits", decided_by=user.username
        )
    finally:
        db.close()


class RejectRequest(BaseModel):
    comment: str = Field(min_length=1)


@router.post("/{draft_id}/reject", response_model=ApproveOut, status_code=status.HTTP_200_OK)
def reject_draft(
    draft_id: str,
    payload: Annotated[RejectRequest, Body()],
    user: Annotated[User, Depends(require_role("reviewer"))],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> ApproveOut:
    db = factory()
    try:
        draft = db.get(Draft, draft_id)
        if draft is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown draft")
        if draft.status != "awaiting_review":
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail=f"Draft is not awaiting review (status={draft.status})",
            )
        draft.status = "rejected"
        db.add(
            ReviewDecision(
                draft_id=draft.id,
                decision="reject",
                comment=payload.comment,
                edited_markdown=None,
                actor_user_id=user.id,
                actor_role=user.role,
            )
        )
        run = db.get(Run, draft.run_id)
        if run is not None:
            task = db.get(Task, run.task_id)
            if task is not None:
                task.status = "rejected"
        db.commit()
        return ApproveOut(draft_id=draft.id, decision="reject", decided_by=user.username)
    finally:
        db.close()
