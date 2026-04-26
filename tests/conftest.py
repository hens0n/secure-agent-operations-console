from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from soc.config import Settings
from soc.store.db import init_db, make_engine, make_session_factory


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
