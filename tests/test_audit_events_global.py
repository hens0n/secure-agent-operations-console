from __future__ import annotations

from fastapi.testclient import TestClient

from soc.main import create_app


def test_list_events_returns_role_violations() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        # Trigger a role_violation
        c.post("/api/reviews/does-not-matter/approve")
        r = c.get("/api/audit/events?kind=role_violation")
    assert r.status_code == 200
    items = r.json()
    assert items, "expected at least one role_violation event"
    assert items[0]["kind"] == "role_violation"
    assert items[0]["actor_role"] == "operator"


def test_list_events_orders_most_recent_first() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        c.post("/api/reviews/first/approve")
        c.post("/api/reviews/second/approve")
        r = c.get("/api/audit/events?kind=role_violation")
    items = r.json()
    assert len(items) >= 2
    # First entry is the latest
    assert items[0]["created_at"] >= items[1]["created_at"]


def test_list_events_requires_session() -> None:
    with TestClient(create_app()) as c:
        r = c.get("/api/audit/events")
    assert r.status_code == 401


def test_list_events_no_kind_returns_all() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        c.post("/api/reviews/anything/approve")  # role_violation
        r = c.get("/api/audit/events")
    assert r.status_code == 200
    assert len(r.json()) >= 1
