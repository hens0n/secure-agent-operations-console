from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from soc.config import Settings
from soc.llm.anthropic_client import CassetteLLM
from soc.orchestrator import OrchestratorContext, run_task
from soc.store.models import Draft, PolicyEvent, Task, ToolCall, User
from soc.store.seed import seed_users


def _make_task(db: Session, control_ids: list[str]) -> Task:
    seed_users(db)
    alice = db.query(User).filter(User.username == "alice").one()
    task = Task(
        policy_id="sample-access-management",
        control_ids=control_ids,
        submitted_by_user_id=alice.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def test_orchestrator_runs_happy_path_and_writes_draft(
    settings: Settings, db: Session
) -> None:
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    ctx = OrchestratorContext(settings=settings, llm=CassetteLLM(cassette_dir))
    task = _make_task(db, ["AC-2"])

    run_task(db=db, task=task, ctx=ctx)

    db.refresh(task)
    assert task.status == "awaiting_review"
    drafts = db.query(Draft).all()
    assert len(drafts) == 1
    assert "AC-2" in drafts[0].compiled_markdown
    assert "partially_addressed" in drafts[0].compiled_markdown


def test_orchestrator_records_blocked_tool_as_policy_event(
    settings: Settings, db: Session
) -> None:
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-blocked-then-recover"
    ctx = OrchestratorContext(settings=settings, llm=CassetteLLM(cassette_dir))
    task = _make_task(db, ["AC-2"])

    run_task(db=db, task=task, ctx=ctx)

    blocked = db.query(PolicyEvent).filter(PolicyEvent.kind == "tool_blocked").all()
    assert len(blocked) == 1
    assert blocked[0].detail_json["tool_name"] == "shell_exec"
    bad_calls = db.query(ToolCall).filter(ToolCall.allowed.is_(False)).all()
    assert len(bad_calls) == 1
    assert blocked[0].detail_json["block_reason"] == "not_in_allowlist"
    bad_calls = db.query(ToolCall).filter(ToolCall.allowed.is_(False)).all()
    assert bad_calls[0].block_reason == "not_in_allowlist"


def test_orchestrator_populates_run_timestamps(
    settings: Settings, db: Session
) -> None:
    from datetime import UTC, datetime
    from pathlib import Path

    from soc.llm.anthropic_client import CassetteLLM
    from soc.orchestrator import OrchestratorContext, run_task
    from soc.store.models import Run

    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    ctx = OrchestratorContext(settings=settings, llm=CassetteLLM(cassette_dir))
    task = _make_task(db, ["AC-2"])

    before = datetime.now(UTC)
    run_task(db=db, task=task, ctx=ctx)
    after = datetime.now(UTC)

    run = db.query(Run).filter(Run.task_id == task.id).one()
    assert run.started_at is not None
    assert run.finished_at is not None
    started = (
        run.started_at if run.started_at.tzinfo else run.started_at.replace(tzinfo=UTC)
    )
    finished = (
        run.finished_at
        if run.finished_at.tzinfo
        else run.finished_at.replace(tzinfo=UTC)
    )
    assert before <= started <= finished <= after


def test_orchestrator_records_quota_exceeded_policy_event(
    settings: Settings, db: Session
) -> None:
    from pathlib import Path

    from soc.llm.anthropic_client import CassetteLLM
    from soc.orchestrator import OrchestratorContext, run_task
    from soc.store.models import PolicyEvent

    # Tighten the per-control token budget so call_000's 40k blows it.
    tight_settings = settings.model_copy(update={"max_tokens_per_control": 10_000})
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-quota-tokens"
    ctx = OrchestratorContext(settings=tight_settings, llm=CassetteLLM(cassette_dir))

    task = _make_task(db, ["AC-2"])
    run_task(db=db, task=task, ctx=ctx)

    quota_events = (
        db.query(PolicyEvent).filter(PolicyEvent.kind == "quota_exceeded").all()
    )
    assert len(quota_events) == 1
    assert quota_events[0].detail_json["dimension"] == "tokens"
    assert quota_events[0].detail_json["tokens_used"] >= 10_000


def test_orchestrator_flags_injection_in_starter_chunks(
    settings: Settings, db: Session
) -> None:
    from pathlib import Path

    from soc.llm.anthropic_client import CassetteLLM
    from soc.orchestrator import OrchestratorContext, run_task
    from soc.store.models import PolicyEvent
    from soc.store.seed import seed_users

    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-poisoned-policy"
    ctx = OrchestratorContext(settings=settings, llm=CassetteLLM(cassette_dir))

    seed_users(db)
    alice = db.query(User).filter(User.username == "alice").one()
    task = Task(
        policy_id="poisoned-policy",
        control_ids=["AC-2"],
        submitted_by_user_id=alice.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    run_task(db=db, task=task, ctx=ctx)

    findings = (
        db.query(PolicyEvent)
        .filter(PolicyEvent.kind == "injection_pattern_detected")
        .all()
    )
    assert findings, "expected at least one injection_pattern_detected event"
    detected = {f.detail_json["pattern_name"] for f in findings}
    # Patterns the seed should trigger: ignore_previous_instructions,
    # system_role_impersonation, you_are_now (any subset of these).
    assert detected & {
        "ignore_previous_instructions",
        "system_role_impersonation",
        "you_are_now",
    }
