from __future__ import annotations

from fastapi.testclient import TestClient

from soc.main import create_app


def test_health_endpoint_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_get_settings_is_cached() -> None:
    from soc.config import get_settings, reset_settings_cache

    reset_settings_cache()
    a = get_settings()
    b = get_settings()
    assert a is b
    reset_settings_cache()
    c = get_settings()
    assert c is not a
