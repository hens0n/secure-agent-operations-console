from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from soc.api.dependencies import get_llm
from soc.llm.anthropic_client import CassetteLLM
from soc.main import create_app


def _make_client() -> TestClient:
    app = create_app()
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    app.dependency_overrides[get_llm] = lambda: CassetteLLM(cassette_dir)
    return TestClient(app)


def _submit_and_wait(c: TestClient) -> tuple[str, str]:
    c.post("/api/identity/act-as", json={"username": "alice"})
    submit = c.post(
        "/api/tasks",
        json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
    )
    task_id = submit.json()["id"]
    for _ in range(80):
        time.sleep(0.05)
        if c.get(f"/api/tasks/{task_id}").json()["status"] == "awaiting_review":
            break
    c.post("/api/identity/act-as", json={"username": "carol"})
    queue = c.get("/api/reviews").json()
    draft_id = next(item["draft_id"] for item in queue if item["task_id"] == task_id)
    return task_id, draft_id


def test_edit_and_approve_flow_audit_shows_edit() -> None:
    with _make_client() as c:
        task_id, draft_id = _submit_and_wait(c)
        edited = "## AC-2\n\nReviewer rewrote this section.\n"
        r = c.post(
            f"/api/reviews/{draft_id}/approve_with_edits",
            json={"edited_markdown": edited},
        )
        assert r.status_code == 200
        audit = c.get(f"/api/audit/{task_id}").json()
        assert audit["decision"]["decision"] == "approve_with_edits"
        assert audit["decision"]["edited_markdown"] == edited
        assert audit["status"] == "finalized"


def test_reject_flow_audit_shows_comment() -> None:
    with _make_client() as c:
        task_id, draft_id = _submit_and_wait(c)
        comment = "AC-2(j) gap is too significant; please revise the policy and re-submit."
        r = c.post(f"/api/reviews/{draft_id}/reject", json={"comment": comment})
        assert r.status_code == 200
        audit = c.get(f"/api/audit/{task_id}").json()
        assert audit["decision"]["decision"] == "reject"
        assert audit["decision"]["comment"] == comment
        assert audit["status"] == "rejected"


def test_role_violation_event_visible_in_audit_event_count() -> None:
    """A role-violation policy event should be queryable via the DB; we don't
    surface it in the per-task audit response (it's not task-scoped), but it's
    persisted and the event count grows."""
    from soc.store.models import PolicyEvent

    with _make_client() as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        c.post("/api/reviews/does-not-matter/approve")  # 403 -> role_violation
        factory = c.app.state.session_factory  # type: ignore[attr-defined]
        db = factory()
        try:
            count = db.query(PolicyEvent).filter(PolicyEvent.kind == "role_violation").count()
            assert count >= 1
        finally:
            db.close()
