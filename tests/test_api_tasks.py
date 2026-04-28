from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from soc.api.dependencies import get_llm
from soc.llm.anthropic_client import CassetteLLM
from soc.main import create_app


def _client_with_cassette(cassette_subdir: str) -> TestClient:
    app = create_app()
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / cassette_subdir
    app.dependency_overrides[get_llm] = lambda: CassetteLLM(cassette_dir)
    return TestClient(app)


def test_catalog_lists_seeded_policies_and_families() -> None:
    with TestClient(create_app()) as c:
        r = c.get("/api/tasks/catalog")
    assert r.status_code == 200
    assert "sample-access-management" in r.json()["policies"]
    assert "AC" in r.json()["control_families"]


def test_operator_can_submit_task_and_poll_status() -> None:
    with _client_with_cassette("agent-happy-path") as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        r = c.post(
            "/api/tasks",
            json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
        )
        assert r.status_code == 201
        task_id = r.json()["id"]

        for _ in range(50):
            time.sleep(0.05)
            poll = c.get(f"/api/tasks/{task_id}")
            assert poll.status_code == 200
            if poll.json()["status"] == "awaiting_review":
                break
        else:
            raise AssertionError("Task never reached awaiting_review")


def test_reviewer_cannot_submit_task() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "carol"})
        r = c.post(
            "/api/tasks",
            json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
        )
    assert r.status_code == 403


def test_unknown_policy_is_rejected() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        r = c.post(
            "/api/tasks", json={"policy_id": "nope", "control_ids": ["AC-2"]}
        )
    assert r.status_code == 400


def test_get_task_requires_session() -> None:
    with TestClient(create_app()) as c:
        r = c.get("/api/tasks/anything")
    assert r.status_code == 401


def test_event_loop_not_blocked_during_orchestrator_run() -> None:
    """While a task is running inside the worker, /api/health must still
    respond promptly. With a synchronous run_task call directly inside
    the async job, this test would observe seconds-long latency on
    /api/health while the agent loop runs."""
    import time
    from pathlib import Path

    from soc.api.dependencies import get_llm
    from soc.llm.anthropic_client import CassetteLLM
    from soc.main import create_app

    app = create_app()
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    app.dependency_overrides[get_llm] = lambda: CassetteLLM(cassette_dir)

    with TestClient(app) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        r = c.post(
            "/api/tasks",
            json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
        )
        assert r.status_code == 201

        # Hammer /api/health while the task runs and assert each call
        # returns within a reasonable bound.
        for _ in range(10):
            t0 = time.perf_counter()
            h = c.get("/api/health")
            elapsed = time.perf_counter() - t0
            assert h.status_code == 200
            assert elapsed < 0.5, f"/api/health took {elapsed:.3f}s while task ran"
            time.sleep(0.05)
