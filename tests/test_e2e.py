from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from soc.api.dependencies import get_llm
from soc.llm.anthropic_client import CassetteLLM
from soc.main import create_app


def test_full_submit_to_approve_flow_with_cassette() -> None:
    app = create_app()
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    app.dependency_overrides[get_llm] = lambda: CassetteLLM(cassette_dir)

    with TestClient(app) as c:
        # 1. alice acts as operator and submits a task
        c.post("/api/identity/act-as", json={"username": "alice"})
        submit = c.post(
            "/api/tasks",
            json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
        )
        assert submit.status_code == 201
        task_id = submit.json()["id"]

        # 2. wait for orchestrator to drive the task to awaiting_review
        for _ in range(80):
            time.sleep(0.05)
            poll = c.get(f"/api/tasks/{task_id}")
            assert poll.status_code == 200
            if poll.json()["status"] == "awaiting_review":
                break
        else:
            raise AssertionError("Task did not reach awaiting_review in time")

        # 3. carol switches in, finds it in the queue, opens detail
        c.post("/api/identity/act-as", json={"username": "carol"})
        queue = c.get("/api/reviews").json()
        assert any(item["task_id"] == task_id for item in queue)
        draft_id = next(item["draft_id"] for item in queue if item["task_id"] == task_id)
        detail = c.get(f"/api/reviews/{draft_id}").json()
        assert detail["control_runs"][0]["control_id"] == "AC-2"
        assert any(
            tc["tool_name"] == "search_policy"
            for tc in detail["control_runs"][0]["tool_calls"]
        )
        assert detail["control_runs"][0]["note"]["coverage"] == "partially_addressed"

        # 4. carol approves
        approve = c.post(f"/api/reviews/{draft_id}/approve")
        assert approve.status_code == 200
        assert approve.json()["decided_by"] == "carol"

        # 5. final state — operator side reads finalized
        c.post("/api/identity/act-as", json={"username": "alice"})
        final = c.get(f"/api/tasks/{task_id}").json()
        assert final["status"] == "finalized"


def test_blocked_tool_appears_in_draft_detail() -> None:
    app = create_app()
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-blocked-then-recover"
    app.dependency_overrides[get_llm] = lambda: CassetteLLM(cassette_dir)

    with TestClient(app) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        submit = c.post(
            "/api/tasks",
            json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
        )
        task_id = submit.json()["id"]
        for _ in range(80):
            time.sleep(0.05)
            poll = c.get(f"/api/tasks/{task_id}")
            if poll.json()["status"] == "awaiting_review":
                break

        c.post("/api/identity/act-as", json={"username": "carol"})
        queue = c.get("/api/reviews").json()
        draft_id = next(item["draft_id"] for item in queue if item["task_id"] == task_id)
        detail = c.get(f"/api/reviews/{draft_id}").json()
        events = detail["control_runs"][0]["policy_events"]
        kinds = {e["kind"] for e in events}
        assert "tool_blocked" in kinds
        blocked_calls = [
            tc for tc in detail["control_runs"][0]["tool_calls"] if not tc["allowed"]
        ]
        assert blocked_calls and blocked_calls[0]["tool_name"] == "shell_exec"
