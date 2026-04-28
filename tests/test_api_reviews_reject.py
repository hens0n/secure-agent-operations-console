from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from soc.api.dependencies import get_llm
from soc.llm.anthropic_client import CassetteLLM
from soc.main import create_app


def _seed_a_draft(c: TestClient) -> str:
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


def test_reviewer_can_reject_with_comment() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        r = c.post(
            f"/api/reviews/{draft_id}/reject",
            json={"comment": "Insufficient evidence; please re-run."},
        )
    assert r.status_code == 200
    assert r.json()["decision"] == "reject"


def test_operator_cannot_reject() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        c.post("/api/identity/act-as", json={"username": "alice"})
        r = c.post(
            f"/api/reviews/{draft_id}/reject",
            json={"comment": "should not work"},
        )
    assert r.status_code == 403


def test_reject_marks_task_rejected_not_finalized() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        detail = c.get(f"/api/reviews/{draft_id}").json()
        task_id = detail["task_id"]
        c.post(
            f"/api/reviews/{draft_id}/reject",
            json={"comment": "needs more evidence"},
        )
        c.post("/api/identity/act-as", json={"username": "alice"})
        status_resp = c.get(f"/api/tasks/{task_id}")
    assert status_resp.json()["status"] == "rejected"


def test_double_reject_returns_conflict() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        c.post(f"/api/reviews/{draft_id}/reject", json={"comment": "first"})
        r = c.post(f"/api/reviews/{draft_id}/reject", json={"comment": "second"})
    assert r.status_code == 409


def test_empty_comment_is_422() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        r = c.post(f"/api/reviews/{draft_id}/reject", json={"comment": ""})
    assert r.status_code == 422
