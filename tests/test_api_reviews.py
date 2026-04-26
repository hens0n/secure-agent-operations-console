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
