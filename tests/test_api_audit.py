from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from soc.api.dependencies import get_llm
from soc.llm.anthropic_client import CassetteLLM
from soc.main import create_app


def _seed_finalized_task(c: TestClient) -> tuple[str, str]:
    c.post("/api/identity/act-as", json={"username": "alice"})
    submit = c.post(
        "/api/tasks",
        json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
    )
    task_id = submit.json()["id"]
    c.post("/api/identity/act-as", json={"username": "carol"})
    for _ in range(50):
        time.sleep(0.05)
        r = c.get("/api/reviews")
        if r.status_code == 200 and r.json():
            break
    queue = c.get("/api/reviews").json()
    draft_id = next(item["draft_id"] for item in queue if item["task_id"] == task_id)
    c.post(f"/api/reviews/{draft_id}/approve")
    return task_id, draft_id


def _client() -> TestClient:
    app = create_app()
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    app.dependency_overrides[get_llm] = lambda: CassetteLLM(cassette_dir)
    return TestClient(app)


def test_audit_list_includes_finalized_task() -> None:
    with _client() as c:
        task_id, _ = _seed_finalized_task(c)
        r = c.get("/api/audit")
    assert r.status_code == 200
    items = r.json()
    match = next((i for i in items if i["task_id"] == task_id), None)
    assert match is not None
    assert match["status"] == "finalized"
    assert match["decision"] == "approve"
    assert match["decided_by"] == "carol"


def test_audit_detail_includes_full_forward_closure() -> None:
    with _client() as c:
        task_id, _ = _seed_finalized_task(c)
        r = c.get(f"/api/audit/{task_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["task_id"] == task_id
    assert body["run"] is not None
    assert body["run"]["status"] == "done"
    assert body["control_runs"][0]["control_id"] == "AC-2"
    assert body["draft_markdown"] is not None
    assert body["decision"]["decision"] == "approve"


def test_audit_requires_session() -> None:
    with TestClient(create_app()) as c:
        r = c.get("/api/audit")
    assert r.status_code == 401


def test_audit_unknown_task_is_404() -> None:
    with _client() as c:
        c.post("/api/identity/act-as", json={"username": "carol"})
        r = c.get("/api/audit/does-not-exist")
    assert r.status_code == 404
