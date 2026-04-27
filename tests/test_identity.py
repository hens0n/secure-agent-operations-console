from __future__ import annotations

from fastapi.testclient import TestClient

from soc.main import create_app


def _client() -> TestClient:
    return TestClient(create_app())


def test_list_users_returns_seeded_four() -> None:
    with _client() as c:
        r = c.get("/api/identity/users")
    assert r.status_code == 200
    usernames = {u["username"] for u in r.json()}
    assert usernames == {"alice", "bob", "carol", "dan"}


def test_act_as_sets_cookie_and_me_returns_user() -> None:
    with _client() as c:
        r = c.post("/api/identity/act-as", json={"username": "alice"})
        assert r.status_code == 200
        assert r.json()["role"] == "operator"
        me = c.get("/api/identity/me")
        assert me.status_code == 200
        assert me.json()["username"] == "alice"


def test_me_without_cookie_is_401() -> None:
    with _client() as c:
        r = c.get("/api/identity/me")
    assert r.status_code == 401


def test_logout_clears_session() -> None:
    with _client() as c:
        c.post("/api/identity/act-as", json={"username": "carol"})
        c.post("/api/identity/logout")
        r = c.get("/api/identity/me")
    assert r.status_code == 401


def test_act_as_unknown_user_is_404() -> None:
    with _client() as c:
        r = c.post("/api/identity/act-as", json={"username": "nobody"})
    assert r.status_code == 404
