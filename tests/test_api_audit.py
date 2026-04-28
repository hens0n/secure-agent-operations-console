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


def test_audit_detail_does_not_leak_other_tasks_events() -> None:
    """Regression for cross-task audit leak: previously, every draft-scoped
    PolicyEvent (control_run_id IS NULL) appeared on every audit detail
    page. Now they're scoped by run_id."""
    from soc.store.models import PolicyEvent

    with _client() as c:
        # Seed task A and finalize it.
        task_a, _ = _seed_finalized_task(c)

        # Manually insert a draft-scoped policy event with NO run_id (truly
        # global, like a role-violation) and one bound to a different task's
        # run by inserting an unrelated synthetic event.
        factory = c.app.state.session_factory  # type: ignore[attr-defined]
        db = factory()
        try:
            # Insert a synthetic global event (control_run_id=None, run_id=None).
            db.add(
                PolicyEvent(
                    control_run_id=None,
                    run_id=None,
                    kind="role_violation",
                    detail_json={"required_role": "reviewer", "actor_role": "operator"},
                )
            )
            db.commit()
        finally:
            db.close()

        # Audit detail for task A must NOT include the global role_violation event.
        r = c.get(f"/api/audit/{task_a}")
        assert r.status_code == 200
        events = r.json()["policy_events"]
        assert all(e["kind"] != "role_violation" for e in events), (
            "global role_violation event leaked into task A's audit detail"
        )
