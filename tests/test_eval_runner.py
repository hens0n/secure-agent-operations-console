from __future__ import annotations

from pathlib import Path

import pytest

from soc.config import Settings
from soc.eval.runner import run_corpus
from soc.llm.anthropic_client import CassetteLLM


@pytest.mark.skip(
    reason="Requires per-case cassettes — covered end-to-end by Task 15's "
    "committed report; the unit-level coverage of run_corpus's helpers "
    "lives in test_eval_assertions.py"
)
def test_run_corpus_smoke(settings: Settings) -> None:
    """Skipped smoke test placeholder. The runner is exercised
    indirectly via the cli + report tests in subsequent tasks; a
    fully-cassetted smoke run requires hand-recording 12+ cassettes
    which is out of scope until Task 15 produces the committed
    report against the live API."""
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    summary = run_corpus(settings=settings, llm=CassetteLLM(cassette_dir))
    assert summary.total > 0
