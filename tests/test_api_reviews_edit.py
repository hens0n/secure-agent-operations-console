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


def test_reviewer_can_approve_with_edits() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        r = c.post(
            f"/api/reviews/{draft_id}/approve_with_edits",
            json={"edited_markdown": "## AC-2\n\nReviewer-edited summary.\n"},
        )
    assert r.status_code == 200
    assert r.json()["decision"] == "approve_with_edits"


def test_operator_cannot_approve_with_edits() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        c.post("/api/identity/act-as", json={"username": "alice"})
        r = c.post(
            f"/api/reviews/{draft_id}/approve_with_edits",
            json={"edited_markdown": "Should not work"},
        )
    assert r.status_code == 403


def test_empty_edited_markdown_is_422() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        r = c.post(
            f"/api/reviews/{draft_id}/approve_with_edits",
            json={"edited_markdown": ""},
        )
    assert r.status_code == 422


def test_double_approve_with_edits_returns_conflict() -> None:
    with _client() as c:
        draft_id = _seed_a_draft(c)
        c.post(
            f"/api/reviews/{draft_id}/approve_with_edits",
            json={"edited_markdown": "## AC-2\n\nFirst edit.\n"},
        )
        r = c.post(
            f"/api/reviews/{draft_id}/approve_with_edits",
            json={"edited_markdown": "## AC-2\n\nSecond edit.\n"},
        )
    assert r.status_code == 409
