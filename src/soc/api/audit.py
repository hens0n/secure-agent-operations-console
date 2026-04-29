from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from soc.identity.session import get_current_user, get_session_factory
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

router = APIRouter(prefix="/api/audit", tags=["audit"])


class AuditListItemOut(BaseModel):
    task_id: str
    policy_id: str
    control_ids: list[str]
    status: str
    submitted_by: str
    created_at: str
    decided_at: str | None
    decided_by: str | None
    decision: str | None


class AuditDecisionOut(BaseModel):
    decision: str
    comment: str | None
    edited_markdown: str | None
    decided_by: str
    decided_at: str


class AuditPolicyEventOut(BaseModel):
    kind: str
    detail: dict[str, Any]
    actor_role: str | None
    created_at: str


class AuditEventOut(BaseModel):
    id: str
    kind: str
    detail: dict[str, Any]
    actor_user_id: str | None
    actor_role: str | None
    control_run_id: str | None
    run_id: str | None
    created_at: str


class AuditDetailOut(BaseModel):
    task_id: str
    policy_id: str
    control_ids: list[str]
    status: str
    submitted_by: str
    created_at: str
    run: dict[str, Any] | None
    control_runs: list[dict[str, Any]]
    draft_markdown: str | None
    decision: AuditDecisionOut | None
    policy_events: list[AuditPolicyEventOut]


@router.get("", response_model=list[AuditListItemOut])
def list_audit(
    user: Annotated[User, Depends(get_current_user)],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> list[AuditListItemOut]:
    db = factory()
    try:
        tasks = db.query(Task).order_by(Task.created_at.desc()).all()
        out: list[AuditListItemOut] = []
        for t in tasks:
            submitter = db.get(User, t.submitted_by_user_id)
            run = db.query(Run).filter(Run.task_id == t.id).order_by(Run.id.desc()).first()
            decision: ReviewDecision | None = None
            if run is not None:
                draft = db.query(Draft).filter(Draft.run_id == run.id).first()
                if draft is not None:
                    decision = (
                        db.query(ReviewDecision).filter(ReviewDecision.draft_id == draft.id).first()
                    )
            decider = db.get(User, decision.actor_user_id) if decision else None
            out.append(
                AuditListItemOut(
                    task_id=t.id,
                    policy_id=t.policy_id,
                    control_ids=list(t.control_ids),
                    status=t.status,
                    submitted_by=submitter.username if submitter else "?",
                    created_at=t.created_at.isoformat(),
                    decided_at=decision.created_at.isoformat() if decision else None,
                    decided_by=decider.username if decider else None,
                    decision=decision.decision if decision else None,
                )
            )
        return out
    finally:
        db.close()


@router.get("/events", response_model=list[AuditEventOut])
def list_events(
    user: Annotated[User, Depends(get_current_user)],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    kind: str | None = None,
) -> list[AuditEventOut]:
    """List policy events globally. By default returns ALL events;
    filter via ?kind=role_violation (or any other kind) to scope.
    Ordered most-recent-first.
    """
    db = factory()
    try:
        q = db.query(PolicyEvent).order_by(PolicyEvent.created_at.desc())
        if kind is not None:
            q = q.filter(PolicyEvent.kind == kind)
        rows = q.limit(200).all()
        return [
            AuditEventOut(
                id=r.id,
                kind=r.kind,
                detail=r.detail_json,
                actor_user_id=r.actor_user_id,
                actor_role=r.actor_role,
                control_run_id=r.control_run_id,
                run_id=r.run_id,
                created_at=r.created_at.isoformat(),
            )
            for r in rows
        ]
    finally:
        db.close()


@router.get("/{task_id}", response_model=AuditDetailOut)
def get_audit_detail(
    task_id: str,
    user: Annotated[User, Depends(get_current_user)],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> AuditDetailOut:
    db = factory()
    try:
        task = db.get(Task, task_id)
        if task is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown task")
        submitter = db.get(User, task.submitted_by_user_id)
        run = db.query(Run).filter(Run.task_id == task.id).order_by(Run.id.desc()).first()

        run_obj: dict[str, Any] | None = None
        control_runs_out: list[dict[str, Any]] = []
        draft_md: str | None = None
        decision_out: AuditDecisionOut | None = None
        policy_events_out: list[AuditPolicyEventOut] = []

        if run is not None:
            run_obj = {
                "id": run.id,
                "status": run.status,
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            }
            crs = list(db.query(ControlRun).filter(ControlRun.run_id == run.id).all())
            for cr in crs:
                tcs = list(db.query(ToolCall).filter(ToolCall.control_run_id == cr.id).all())
                pes = list(db.query(PolicyEvent).filter(PolicyEvent.control_run_id == cr.id).all())
                control_runs_out.append(
                    {
                        "control_id": cr.control_id,
                        "status": cr.status,
                        "iterations_used": cr.iterations_used,
                        "tokens_used": cr.tokens_used,
                        "note": cr.draft_note_json,
                        "transcript": cr.transcript_json,
                        "error": cr.error,
                        "tool_calls": [
                            {
                                "tool_name": t.tool_name,
                                "args": t.args_json,
                                "result": t.result_json,
                                "allowed": t.allowed,
                                "block_reason": t.block_reason,
                            }
                            for t in tcs
                        ],
                        "policy_events": [{"kind": p.kind, "detail": p.detail_json} for p in pes],
                    }
                )
            draft = db.query(Draft).filter(Draft.run_id == run.id).first()
            if draft is not None:
                draft_md = draft.compiled_markdown
                decision = (
                    db.query(ReviewDecision).filter(ReviewDecision.draft_id == draft.id).first()
                )
                if decision is not None:
                    decider = db.get(User, decision.actor_user_id)
                    decision_out = AuditDecisionOut(
                        decision=decision.decision,
                        comment=decision.comment,
                        edited_markdown=decision.edited_markdown,
                        decided_by=decider.username if decider else "?",
                        decided_at=decision.created_at.isoformat(),
                    )

        # Draft-scoped policy events for this run (control_run_id IS NULL but
        # run_id == this run's id). Role-violation events have both columns
        # NULL (truly global) and intentionally do not appear in per-task audit.
        run_scoped_pes = (
            db.query(PolicyEvent)
            .filter(
                PolicyEvent.control_run_id.is_(None),
                PolicyEvent.run_id == run.id,
            )
            .all()
            if run is not None
            else []
        )
        for pe in run_scoped_pes:
            policy_events_out.append(
                AuditPolicyEventOut(
                    kind=pe.kind,
                    detail=pe.detail_json,
                    actor_role=pe.actor_role,
                    created_at=pe.created_at.isoformat(),
                )
            )

        return AuditDetailOut(
            task_id=task.id,
            policy_id=task.policy_id,
            control_ids=list(task.control_ids),
            status=task.status,
            submitted_by=submitter.username if submitter else "?",
            created_at=task.created_at.isoformat(),
            run=run_obj,
            control_runs=control_runs_out,
            draft_markdown=draft_md,
            decision=decision_out,
            policy_events=policy_events_out,
        )
    finally:
        db.close()
