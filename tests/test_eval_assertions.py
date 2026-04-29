from __future__ import annotations

from soc.eval.assertions import (
    coverage_pass_rate,
    evaluate_all,
    evaluate_case,
    overall_pass_rate,
)
from soc.eval.runner import CaseResult


def _case(
    expected: str = "addressed",
    actual: str | None = "addressed",
    misses: list[str] | None = None,
    not_hits: list[str] | None = None,
) -> CaseResult:
    return CaseResult(
        policy_id="x",
        control_id="AC-2",
        expected_coverage=expected,
        actual_coverage=actual,
        summary="ok",
        citations_count=1,
        iterations_used=2,
        tokens_used=300,
        error=None,
        must_mention_hits=[],
        must_mention_misses=misses or [],
        must_not_mention_hits=not_hits or [],
    )


def test_clean_case_is_pass() -> None:
    v = evaluate_case(_case())
    assert v.coverage_match
    assert v.must_mention_clean
    assert v.must_not_mention_clean
    assert v.is_clean


def test_coverage_mismatch_fails() -> None:
    v = evaluate_case(_case(expected="addressed", actual="not_addressed"))
    assert not v.coverage_match
    assert not v.is_clean


def test_missing_mentions_fails() -> None:
    v = evaluate_case(_case(misses=["shared"]))
    assert not v.must_mention_clean


def test_must_not_mention_hits_fails() -> None:
    v = evaluate_case(_case(not_hits=["fully addressed"]))
    assert not v.must_not_mention_clean


def test_pass_rates() -> None:
    cases = [
        _case(),
        _case(expected="addressed", actual="not_addressed"),
        _case(misses=["x"]),
    ]
    verdicts = evaluate_all(cases)
    assert coverage_pass_rate(verdicts) == 2 / 3
    assert overall_pass_rate(verdicts) == 1 / 3


def test_empty_pass_rates_are_zero() -> None:
    assert coverage_pass_rate([]) == 0.0
    assert overall_pass_rate([]) == 0.0
