from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from soc.config import Settings
from soc.store.db import init_db, make_engine, make_session_factory
from soc.store.models import ControlRun, Run, Task, ToolCall, User


def test_can_create_user_and_task_with_relationships(db: Session) -> None:
    user = User(username="alice", role="operator", display_name="Alice")
    db.add(user)
    db.flush()

    task = Task(
        policy_id="sample-access-management",
        control_ids=["AC-2"],
        submitted_by_user_id=user.id,
    )
    db.add(task)
    db.flush()

    run = Run(task_id=task.id)
    db.add(run)
    db.flush()

    control_run = ControlRun(run_id=run.id, control_id="AC-2")
    db.add(control_run)
    db.flush()

    db.add(
        ToolCall(
            control_run_id=control_run.id,
            tool_name="search_policy",
            args_json={"query": "access"},
        )
    )
    db.commit()

    fetched = db.get(Task, task.id)
    assert fetched is not None
    assert fetched.runs[0].control_runs[0].tool_calls[0].tool_name == "search_policy"


def test_make_engine_resolves_relative_sqlite_path_against_project_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: relative sqlite:/// URLs must resolve against project_root,
    not against the process CWD at engine connect time."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    other_cwd = tmp_path / "elsewhere"
    other_cwd.mkdir()

    monkeypatch.chdir(other_cwd)

    settings = Settings(
        database_url="sqlite:///./data/soc.db",
        anthropic_api_key="sk-test",
        project_root=project_root,
        seed_dir=project_root / "seed",
    )
    engine = make_engine(settings)
    init_db(engine)

    expected = (project_root / "data" / "soc.db").resolve()
    assert expected.exists(), f"db file missing at {expected}"
    assert not (other_cwd / "data" / "soc.db").exists()

    factory = make_session_factory(engine)
    s = factory()
    s.add(User(username="zelda", role="operator", display_name="Zelda"))
    s.commit()
    s.close()
