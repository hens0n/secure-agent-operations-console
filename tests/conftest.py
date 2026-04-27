from __future__ import annotations

import os
import tempfile
from pathlib import Path

# DATABASE_URL must be set before any soc.* import, because Settings()
# reads env at instantiation time and get_settings() caches the result
# via lru_cache on first call from the FastAPI lifespan. Tests that
# need a fresh Settings instance can call reset_settings_cache() from
# soc.config (or monkeypatch DATABASE_URL and reset).
_TEST_DB_DIR = Path(tempfile.mkdtemp(prefix="soc-test-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TEST_DB_DIR / 'soc.db'}")

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from soc.config import Settings  # noqa: E402
from soc.store.db import init_db, make_engine, make_session_factory  # noqa: E402


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        anthropic_api_key="sk-test",
        project_root=tmp_path,
        seed_dir=Path(__file__).resolve().parents[1] / "seed",
    )


@pytest.fixture
def engine(settings: Settings) -> Engine:
    eng = make_engine(settings)
    init_db(eng)
    return eng


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return make_session_factory(engine)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    s = session_factory()
    try:
        yield s
    finally:
        s.close()
