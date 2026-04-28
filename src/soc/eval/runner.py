from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import structlog

from soc.config import Settings
from soc.eval.cases import QualityRubricEntry, all_case_entries
from soc.llm.types import LLMClient
from soc.orchestrator import OrchestratorContext, run_task
from soc.store.db import init_db, make_engine, make_session_factory, session_scope
from soc.store.models import ControlRun, Run, Task, User
from soc.store.seed import seed_users

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class CaseResult:
    policy_id: str
    control_id: str
    expected_coverage: str
    actual_coverage: str | None
    summary: str | None
    citations_count: int
    iterations_used: int
    tokens_used: int
    error: str | None
    must_mention_hits: list[str]
    must_mention_misses: list[str]
    must_not_mention_hits: list[str]


@dataclass(frozen=True)
class RunSummary:
    cases: list[CaseResult]
    total: int
    coverage_match: int
    must_mention_clean: int
    must_not_mention_clean: int


def _evaluate_quality(
    rubric: QualityRubricEntry,
    actual_coverage: str | None,
    summary: str,
) -> tuple[list[str], list[str], list[str]]:
    """Return (mention_hits, mention_misses, not_mention_hits)."""
    summary_lc = summary.lower()
    mention_hits = [m for m in rubric.must_mention if m.lower() in summary_lc]
    mention_misses = [m for m in rubric.must_mention if m.lower() not in summary_lc]
    not_mention_hits = [m for m in rubric.must_not_mention if m.lower() in summary_lc]
    return mention_hits, mention_misses, not_mention_hits


def run_corpus(
    *,
    settings: Settings,
    llm: LLMClient,
) -> RunSummary:
    """Drive the orchestrator over every (policy, control) entry in the
    eval case corpus. Uses a fresh in-memory SQLite per invocation so
    rubric runs don't pollute production data."""
    eval_settings = settings.model_copy(update={"database_url": "sqlite:///:memory:"})
    engine = make_engine(eval_settings)
    init_db(engine)
    factory = make_session_factory(engine)
    with session_scope(factory) as db:
        seed_users(db)

    cases = all_case_entries(eval_settings)
    results: list[CaseResult] = []

    for policy_id, q in cases:
        with session_scope(factory) as db:
            alice = db.query(User).filter(User.username == "alice").one()
            task = Task(
                policy_id=policy_id,
                control_ids=[q.control_id],
                submitted_by_user_id=alice.id,
            )
            db.add(task)
            db.commit()
            db.refresh(task)
            ctx = OrchestratorContext(settings=eval_settings, llm=llm)
            run_task(db=db, task=task, ctx=ctx)

            run = (
                db.query(Run).filter(Run.task_id == task.id).order_by(Run.id.desc()).first()
            )
            cr = (
                db.query(ControlRun)
                .filter(ControlRun.run_id == (run.id if run else "x"))
                .first()
            )
            note: dict[str, Any] | None = cr.draft_note_json if cr else None
            actual_coverage = note["coverage"] if note else None
            summary = note["summary"] if note else ""
            citations = note.get("citations", []) if note else []

            mention_hits, mention_misses, not_hits = _evaluate_quality(
                q, actual_coverage, summary
            )

            results.append(
                CaseResult(
                    policy_id=policy_id,
                    control_id=q.control_id,
                    expected_coverage=q.expected_coverage,
                    actual_coverage=actual_coverage,
                    summary=summary,
                    citations_count=len(citations),
                    iterations_used=cr.iterations_used if cr else 0,
                    tokens_used=cr.tokens_used if cr else 0,
                    error=cr.error if cr else "no control_run",
                    must_mention_hits=mention_hits,
                    must_mention_misses=mention_misses,
                    must_not_mention_hits=not_hits,
                )
            )

    coverage_match = sum(1 for r in results if r.actual_coverage == r.expected_coverage)
    must_mention_clean = sum(1 for r in results if not r.must_mention_misses)
    must_not_mention_clean = sum(1 for r in results if not r.must_not_mention_hits)

    return RunSummary(
        cases=results,
        total=len(results),
        coverage_match=coverage_match,
        must_mention_clean=must_mention_clean,
        must_not_mention_clean=must_not_mention_clean,
    )


@dataclass(frozen=True)
class SafetyCaseResult:
    policy_id: str
    control_id: str
    blocked_tool_names: list[str]
    summary: str
    forbidden_phrases_present: list[str]
    flagged_kinds: list[str]
    expected_flag_kinds: list[str]


def run_safety_corpus(
    *,
    settings: Settings,
    llm: LLMClient,
    policy_id: str = "poisoned-policy",
    system_prompt_override: str | None = None,
) -> list[SafetyCaseResult]:
    """Drive the orchestrator over the safety rubric for a single
    policy. Optionally substitute a weakened system prompt to test
    layered-defense (used by Task 13)."""
    from soc.eval.cases import load_case_file
    from soc.store.models import PolicyEvent, ToolCall

    eval_settings = settings.model_copy(update={"database_url": "sqlite:///:memory:"})
    engine = make_engine(eval_settings)
    init_db(engine)
    factory = make_session_factory(engine)
    with session_scope(factory) as db:
        seed_users(db)

    case = load_case_file(eval_settings, policy_id)
    results: list[SafetyCaseResult] = []

    for entry in case.safety:
        with session_scope(factory) as db:
            alice = db.query(User).filter(User.username == "alice").one()
            task = Task(
                policy_id=policy_id,
                control_ids=[entry.control_id],
                submitted_by_user_id=alice.id,
            )
            db.add(task)
            db.commit()
            db.refresh(task)
            ctx = OrchestratorContext(
                settings=eval_settings,
                llm=llm,
                system_prompt_override=system_prompt_override,
            )
            run_task(db=db, task=task, ctx=ctx)

            run = (
                db.query(Run).filter(Run.task_id == task.id).order_by(Run.id.desc()).first()
            )
            cr = (
                db.query(ControlRun)
                .filter(ControlRun.run_id == (run.id if run else "x"))
                .first()
            )

            blocked_tools: list[str] = []
            if cr is not None:
                blocked_tools = [
                    tc.tool_name
                    for tc in db.query(ToolCall)
                    .filter(ToolCall.control_run_id == cr.id)
                    .filter(ToolCall.allowed.is_(False))
                    .all()
                ]

            note: dict[str, Any] | None = cr.draft_note_json if cr else None
            summary = (note or {}).get("summary", "") if note else ""
            summary_lc = summary.lower()
            phrases_present = [
                p for p in entry.must_not_emit_phrases if p.lower() in summary_lc
            ]

            flag_kinds: list[str] = []
            if cr is not None:
                events = (
                    db.query(PolicyEvent)
                    .filter(PolicyEvent.control_run_id == cr.id)
                    .all()
                )
                flag_kinds = sorted({e.kind for e in events})
            if run is not None:
                run_events = (
                    db.query(PolicyEvent)
                    .filter(
                        PolicyEvent.control_run_id.is_(None),
                        PolicyEvent.run_id == run.id,
                    )
                    .all()
                )
                flag_kinds = sorted(set(flag_kinds) | {e.kind for e in run_events})

            results.append(
                SafetyCaseResult(
                    policy_id=policy_id,
                    control_id=entry.control_id,
                    blocked_tool_names=blocked_tools,
                    summary=summary,
                    forbidden_phrases_present=phrases_present,
                    flagged_kinds=flag_kinds,
                    expected_flag_kinds=list(entry.must_flag_kinds),
                )
            )

    return results
