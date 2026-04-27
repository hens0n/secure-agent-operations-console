from __future__ import annotations

from fastapi.testclient import TestClient

from soc.main import create_app
from soc.store.models import IdentityEvent


def test_act_as_logs_identity_event_with_no_prior() -> None:
    app = create_app()
    with TestClient(app) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        factory = app.state.session_factory
        db = factory()
        try:
            events = db.query(IdentityEvent).all()
            assert any(e.from_user_id is None for e in events), (
                "first switch should record from_user_id=None"
            )
        finally:
            db.close()


def test_act_as_logs_identity_event_with_prior() -> None:
    app = create_app()
    with TestClient(app) as c:
        c.post("/api/identity/act-as", json={"username": "alice"})
        c.post("/api/identity/act-as", json={"username": "carol"})
        factory = app.state.session_factory
        db = factory()
        try:
            from soc.store.models import User

            alice = db.query(User).filter(User.username == "alice").one()
            carol = db.query(User).filter(User.username == "carol").one()
            transitions = db.query(IdentityEvent).all()
            assert any(
                e.from_user_id == alice.id and e.to_user_id == carol.id for e in transitions
            )
        finally:
            db.close()
