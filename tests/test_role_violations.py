from __future__ import annotations

from fastapi.testclient import TestClient

from soc.main import create_app
from soc.store.models import PolicyEvent


def test_403_writes_role_violation_policy_event() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        # The approve endpoint requires reviewer role; alice is operator
        c.post("/api/reviews/does-not-matter/approve")
        factory = c.app.state.session_factory  # type: ignore[attr-defined]
        db = factory()
        try:
            events = (
                db.query(PolicyEvent).filter(PolicyEvent.kind == "role_violation").all()
            )
            assert events, "no role_violation events recorded"
            ev = events[-1]
            assert ev.detail_json["required_role"] == "reviewer"
            assert ev.detail_json["actor_role"] == "operator"
            assert ev.actor_role == "operator"
            assert ev.actor_user_id is not None
        finally:
            db.close()


def test_reviewer_violates_operator_endpoint_writes_event() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "carol"})
        # /api/tasks POST requires operator
        c.post(
            "/api/tasks",
            json={"policy_id": "sample-access-management", "control_ids": ["AC-2"]},
        )
        factory = c.app.state.session_factory  # type: ignore[attr-defined]
        db = factory()
        try:
            events = (
                db.query(PolicyEvent).filter(PolicyEvent.kind == "role_violation").all()
            )
            assert any(
                e.detail_json["required_role"] == "operator"
                and e.detail_json["actor_role"] == "reviewer"
                for e in events
            )
        finally:
            db.close()


def test_role_violation_event_records_request_path_and_method() -> None:
    with TestClient(create_app()) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        c.post("/api/reviews/some-draft/approve")
        factory = c.app.state.session_factory  # type: ignore[attr-defined]
        db = factory()
        try:
            ev = (
                db.query(PolicyEvent)
                .filter(PolicyEvent.kind == "role_violation")
                .order_by(PolicyEvent.created_at.desc())
                .first()
            )
            assert ev is not None
            assert ev.detail_json["method"] == "POST"
            assert ev.detail_json["path"] == "/api/reviews/some-draft/approve"
        finally:
            db.close()
