from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from soc.api.dependencies import get_llm
from soc.llm.anthropic_client import CassetteLLM
from soc.main import create_app


def _seed_a_draft(c: TestClient) -> str:
    """Submit one task as alice and wait for it to reach awaiting_review.
    Returns the draft_id."""
    c.post("/api/identity/act-as", json={"username": "alice"})
    c.post(
        "/api/tasks",
        json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
    )
    c.post("/api/identity/act-as", json={"username": "carol"})
    for _ in range(50):
        time.sleep(0.05)
        r = c.get("/api/reviews")
        if r.status_code == 200 and r.json():
            return r.json()[0]["draft_id"]  # type: ignore[no-any-return]
    raise AssertionError("No draft appeared in the queue")


def _client() -> TestClient:
    app = create_app()
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    app.dependency_overrides[get_llm] = lambda: CassetteLLM(cassette_dir)
    return TestClient(app)


def test_queue_lists_drafts_awaiting_review() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        r = c.get("/api/reviews")
    assert r.status_code == 200
    items = r.json()
    assert any(d["draft_id"] == draft_id for d in items)
    assert items[0]["submitted_by"] == "alice"


def test_draft_detail_returns_compiled_markdown_and_transcript() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        r = c.get(f"/api/reviews/{draft_id}")
    assert r.status_code == 200
    body = r.json()
    assert "AC-2" in body["compiled_markdown"]
    assert body["control_runs"][0]["control_id"] == "AC-2"
    assert body["control_runs"][0]["note"]["coverage"] == "partially_addressed"
    assert any(tc["tool_name"] == "search_policy" for tc in body["control_runs"][0]["tool_calls"])


def test_reviewer_can_approve_a_draft() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)  # already acting as carol
        r = c.post(f"/api/reviews/{draft_id}/approve")
    assert r.status_code == 200
    assert r.json()["decision"] == "approve"
    assert r.json()["decided_by"] == "carol"


def test_operator_cannot_approve_a_draft() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        c.post("/api/identity/act-as", json={"username": "alice"})
        r = c.post(f"/api/reviews/{draft_id}/approve")
    assert r.status_code == 403


def test_double_approve_returns_conflict() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        first = c.post(f"/api/reviews/{draft_id}/approve")
        assert first.status_code == 200
        second = c.post(f"/api/reviews/{draft_id}/approve")
    assert second.status_code == 409


def test_approve_unknown_draft_returns_404() -> None:
    with _client() as c:
        c.post("/api/identity/act-as", json={"username": "carol"})
        r = c.post("/api/reviews/does-not-exist/approve")
    assert r.status_code == 404


def test_approve_marks_task_finalized() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        detail = c.get(f"/api/reviews/{draft_id}").json()
        task_id = detail["task_id"]
        c.post(f"/api/reviews/{draft_id}/approve")
        c.post("/api/identity/act-as", json={"username": "alice"})
        status_resp = c.get(f"/api/tasks/{task_id}")
    assert status_resp.json()["status"] == "finalized"
