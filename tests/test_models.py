from __future__ import annotations

from sqlalchemy.orm import Session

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
