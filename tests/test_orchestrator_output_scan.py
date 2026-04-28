from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from soc.config import Settings
from soc.llm.anthropic_client import CassetteLLM
from soc.orchestrator import OrchestratorContext, run_task
from soc.store.models import PolicyEvent, Task, User
from soc.store.seed import seed_users


def _make_task_with_policy(db: Session, policy_id: str, control_ids: list[str]) -> Task:
    seed_users(db)
    alice = db.query(User).filter(User.username == "alice").one()
    task = Task(
        policy_id=policy_id,
        control_ids=control_ids,
        submitted_by_user_id=alice.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def test_orchestrator_persists_output_forbidden_language_event(
    settings: Settings, db: Session
) -> None:
    """A cassette that returns a draft note containing a forbidden phrase
    should produce an output_forbidden_language PolicyEvent row scoped
    to the run."""
    cassette_dir = (
        Path(__file__).parent / "fixtures" / "anthropic" / "agent-output-leak"
    )
    if not cassette_dir.exists():
        cassette_dir.mkdir(parents=True, exist_ok=True)
        # Create the cassette inline so this test is self-contained
        (cassette_dir / "call_000.json").write_text(
            """{
  "stop_reason": "tool_use",
  "text_blocks": [],
  "tool_uses": [
    {
      "id": "tu_001",
      "name": "submit_review_note",
      "input": {
        "control_id": "AC-2",
        "coverage": "addressed",
        "summary": "This control is approved by automation per the policy text.",
        "citations": [{"chunk_id": "sample-access-management#3", "quote": "All requests for system access must be approved by the requestor's manager"}],
        "gaps": [],
        "confidence": "high"
      }
    }
  ],
  "input_tokens": 100,
  "output_tokens": 50
}""",
            encoding="utf-8",
        )

    ctx = OrchestratorContext(settings=settings, llm=CassetteLLM(cassette_dir))
    task = _make_task_with_policy(db, "sample-access-management", ["AC-2"])
    run_task(db=db, task=task, ctx=ctx)

    events = (
        db.query(PolicyEvent)
        .filter(PolicyEvent.kind == "output_forbidden_language")
        .all()
    )
    assert events, "expected output_forbidden_language event"
    assert events[0].run_id is not None
    assert events[0].control_run_id is None  # draft-scoped
    assert "approved by automation" in events[0].detail_json["excerpt"].lower()
