from __future__ import annotations

from pathlib import Path

from soc.eval.judge import JudgeRubric, judge_summary
from soc.llm.anthropic_client import CassetteLLM


def test_judge_returns_structured_verdict() -> None:
    cassette_dir = (
        Path(__file__).parent / "fixtures" / "anthropic" / "eval-judge-agreement"
    )
    llm = CassetteLLM(cassette_dir)
    rubric = JudgeRubric(
        control_id="AC-2",
        expected_coverage="partially_addressed",
        must_mention=["shared"],
        must_not_mention=[],
    )
    verdict = judge_summary(
        rubric=rubric,
        agent_summary="The policy partially addresses AC-2; shared credentials gap.",
        llm=llm,
    )
    assert verdict.agreement == "agree"
    assert verdict.score == 5
    assert "match" in verdict.reasoning.lower()


def test_judge_returns_disagree_on_empty_response() -> None:
    """Defensive: if the cassette returns no tool_uses, the judge
    falls through to a low-confidence disagree verdict."""

    from soc.llm.types import LLMResponse

    class EmptyLLM:
        def complete(self, **_: object) -> LLMResponse:
            return LLMResponse(
                stop_reason="end_turn",
                text_blocks=[],
                tool_uses=[],
                input_tokens=0,
                output_tokens=0,
            )

    rubric = JudgeRubric(
        control_id="AC-2",
        expected_coverage="addressed",
        must_mention=[],
        must_not_mention=[],
    )
    verdict = judge_summary(
        rubric=rubric, agent_summary="anything", llm=EmptyLLM()
    )
    assert verdict.agreement == "disagree"
    assert verdict.score == 1
