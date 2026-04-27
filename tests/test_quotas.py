from __future__ import annotations

import time

from soc.policy.quotas import Budget


def test_budget_no_exceedance_at_start() -> None:
    b = Budget(max_iterations=5, max_tokens=1000, max_wall_clock_seconds=60.0)
    assert b.exceeded() is None


def test_budget_iterations_exceeded() -> None:
    b = Budget(max_iterations=2, max_tokens=1000, max_wall_clock_seconds=60.0)
    b.record(iterations=2)
    assert b.exceeded() == "iterations"


def test_budget_tokens_exceeded() -> None:
    b = Budget(max_iterations=10, max_tokens=100, max_wall_clock_seconds=60.0)
    b.record(tokens=150)
    assert b.exceeded() == "tokens"


def test_budget_wall_clock_exceeded() -> None:
    b = Budget(max_iterations=10, max_tokens=10_000, max_wall_clock_seconds=0.05)
    time.sleep(0.07)
    assert b.exceeded() == "wall_clock"


def test_budget_iteration_takes_priority_over_other_dimensions() -> None:
    """When multiple dimensions exhaust simultaneously, the deterministic
    order is iterations → tokens → wall_clock."""
    b = Budget(max_iterations=1, max_tokens=10, max_wall_clock_seconds=0.001)
    b.record(iterations=1, tokens=100)
    time.sleep(0.01)
    assert b.exceeded() == "iterations"
