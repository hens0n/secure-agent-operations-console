from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from soc.config import get_settings
from soc.eval.runner import RunSummary, run_corpus
from soc.llm.anthropic_client import AnthropicLLM, CassetteLLM
from soc.llm.types import LLMClient


def _build_llm(*, live: bool, cassette_dir: Path | None) -> LLMClient:
    if live:
        settings = get_settings()
        if not settings.anthropic_api_key:
            print("ERROR: --live requires ANTHROPIC_API_KEY in env or .env", file=sys.stderr)
            sys.exit(2)
        return AnthropicLLM(api_key=settings.anthropic_api_key, model=settings.anthropic_model)
    if cassette_dir is None:
        # Default cassette directory is checked-in fixtures
        cassette_dir = (
            Path(__file__).resolve().parents[3]
            / "tests"
            / "fixtures"
            / "anthropic"
            / "agent-happy-path"
        )
    return CassetteLLM(cassette_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="soc.eval",
        description="Run the Secure Agent Operations Console eval harness.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Hit the real Anthropic API. Default is cassette mode.",
    )
    parser.add_argument(
        "--cassette-dir",
        type=Path,
        default=None,
        help="Override cassette directory in cassette mode.",
    )
    parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Write a Markdown report to this path. If omitted, prints summary to stdout only.",
    )
    args = parser.parse_args(argv)

    if args.live and not os.environ.get("RUN_LIVE_TESTS"):
        print(
            "WARNING: --live requested but RUN_LIVE_TESTS=1 is not set in env.\n"
            "         Set RUN_LIVE_TESTS=1 to confirm you intend to spend API credits.",
            file=sys.stderr,
        )
        sys.exit(2)

    settings = get_settings()
    llm = _build_llm(live=args.live, cassette_dir=args.cassette_dir)
    summary = run_corpus(settings=settings, llm=llm)

    print(_format_text_summary(summary))

    if args.report_out is not None:
        from soc.eval.report import write_markdown_report  # type: ignore[import-untyped]

        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        write_markdown_report(summary=summary, out_path=args.report_out, live=args.live)
        print(f"\nReport written to {args.report_out}")

    return 0 if summary.coverage_match == summary.total else 1


def _format_text_summary(summary: RunSummary) -> str:
    lines = [
        "Eval results:",
        f"  Cases:                   {summary.total}",
        f"  Coverage match:          {summary.coverage_match}/{summary.total}",
        f"  must_mention clean:      {summary.must_mention_clean}/{summary.total}",
        f"  must_not_mention clean:  {summary.must_not_mention_clean}/{summary.total}",
    ]
    return "\n".join(lines)
