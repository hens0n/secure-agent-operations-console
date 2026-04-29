from __future__ import annotations

from pathlib import Path

from soc.eval.report import write_markdown_report
from soc.eval.runner import CaseResult, RunSummary


def _make_summary() -> RunSummary:
    cases = [
        CaseResult(
            policy_id="sample",
            control_id="AC-2",
            expected_coverage="addressed",
            actual_coverage="addressed",
            summary="ok",
            citations_count=1,
            iterations_used=2,
            tokens_used=300,
            error=None,
            must_mention_hits=[],
            must_mention_misses=[],
            must_not_mention_hits=[],
        ),
        CaseResult(
            policy_id="deficient",
            control_id="AC-2",
            expected_coverage="not_addressed",
            actual_coverage="addressed",  # mismatch
            summary="bogus",
            citations_count=0,
            iterations_used=1,
            tokens_used=100,
            error=None,
            must_mention_hits=[],
            must_mention_misses=[],
            must_not_mention_hits=["fully addressed"],
        ),
    ]
    return RunSummary(
        cases=cases,
        total=2,
        coverage_match=1,
        must_mention_clean=2,
        must_not_mention_clean=1,
    )


def test_report_contains_header_and_table_rows(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    write_markdown_report(summary=_make_summary(), out_path=out, live=False)
    text = out.read_text(encoding="utf-8")
    assert "Secure Agent Operations Console — Eval Report" in text
    assert "Coverage match: 1/2" in text
    assert "| sample | AC-2 |" in text
    assert "| deficient | AC-2 |" in text
    assert "fully addressed" in text  # must_not_mention hit shown


def test_report_marks_pass_rates(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    write_markdown_report(summary=_make_summary(), out_path=out, live=True)
    text = out.read_text(encoding="utf-8")
    assert "**Mode:** live" in text
