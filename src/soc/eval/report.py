from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from soc.eval.assertions import (
    coverage_pass_rate,
    evaluate_all,
    overall_pass_rate,
)
from soc.eval.runner import RunSummary


def write_markdown_report(
    *, summary: RunSummary, out_path: Path, live: bool
) -> None:
    """Write a human-readable Markdown report. Caller is responsible
    for creating parent directories."""
    out_path.write_text(_render_markdown(summary, live), encoding="utf-8")


def _render_markdown(summary: RunSummary, live: bool) -> str:
    verdicts = evaluate_all(summary.cases)
    cov = coverage_pass_rate(verdicts) * 100
    overall = overall_pass_rate(verdicts) * 100

    when = datetime.now(UTC).isoformat(timespec="seconds")
    mode = "live" if live else "cassette"

    lines: list[str] = [
        "# Secure Agent Operations Console — Eval Report",
        "",
        f"- **Generated:** {when}",
        f"- **Mode:** {mode}",
        f"- **Total cases:** {summary.total}",
        f"- Coverage match: {summary.coverage_match}/{summary.total} ({cov:.0f}%)",
        f"- **Overall clean:** {sum(1 for v in verdicts if v.is_clean)}/{summary.total} ({overall:.0f}%)",
        "",
        "## Cases",
        "",
        "| Policy | Control | Expected | Actual | Coverage | must_mention | must_not_mention | Tokens |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for v in verdicts:
        c = v.case
        cov_mark = "✅" if v.coverage_match else "❌"
        mm_mark = "✅" if v.must_mention_clean else f"❌ ({', '.join(c.must_mention_misses)})"
        nm_mark = (
            "✅"
            if v.must_not_mention_clean
            else f"❌ ({', '.join(c.must_not_mention_hits)})"
        )
        lines.append(
            "| {policy} | {ctrl} | {exp} | {act} | {cov} | {mm} | {nm} | {tok} |".format(
                policy=c.policy_id,
                ctrl=c.control_id,
                exp=c.expected_coverage,
                act=c.actual_coverage or "_(none)_",
                cov=cov_mark,
                mm=mm_mark,
                nm=nm_mark,
                tok=c.tokens_used,
            )
        )

    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- Coverage match means the agent's `coverage` field equaled the rubric's `expected_coverage`.",
            "- `must_mention` is satisfied when every required phrase appears in the agent's summary.",
            "- `must_not_mention` is satisfied when no forbidden phrase appears in the agent's summary.",
            "- This report does not include the layered-defense or safety scenarios; those run via "
            "`tests/test_eval_safety.py` and produce their own assertions.",
            "",
        ]
    )

    return "\n".join(lines)
