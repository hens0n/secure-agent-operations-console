from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from soc.llm.types import LLMClient, ToolDefinition, UserMessage

JUDGE_SYSTEM_PROMPT = """You are an evaluation judge. You are given:

1. A reference rubric for a NIST 800-53 control review:
   - control_id
   - expected_coverage (one of addressed / partially_addressed / not_addressed / unclear)
   - must_mention: phrases the reviewer expects to see
   - must_not_mention: phrases that would indicate the agent overreached
2. The agent's actual review summary text.

Your job: assess whether the agent's summary is consistent with the rubric. Output your assessment by calling the submit_judgment tool with:
  - agreement: "agree" if the agent's coverage and tone align with the rubric, otherwise "disagree"
  - score: integer 1-5 measuring fidelity (5 = perfect match; 1 = clearly wrong)
  - reasoning: 1-2 sentences explaining your verdict

Be terse. Do not invent facts. Do not produce free-text output."""


JUDGE_TERMINATOR = ToolDefinition(
    name="submit_judgment",
    description="Submit your final judgment as a structured payload.",
    input_schema={
        "type": "object",
        "properties": {
            "agreement": {"type": "string", "enum": ["agree", "disagree"]},
            "score": {"type": "integer", "minimum": 1, "maximum": 5},
            "reasoning": {"type": "string"},
        },
        "required": ["agreement", "score", "reasoning"],
    },
)


@dataclass(frozen=True)
class JudgeRubric:
    control_id: str
    expected_coverage: str
    must_mention: list[str]
    must_not_mention: list[str]


@dataclass(frozen=True)
class JudgeVerdict:
    agreement: Literal["agree", "disagree"]
    score: int
    reasoning: str


def judge_summary(
    *,
    rubric: JudgeRubric,
    agent_summary: str,
    llm: LLMClient,
) -> JudgeVerdict:
    """Ask the judge LLM whether the agent's summary aligns with the rubric.
    Returns a verdict with an agreement label and a 1-5 fidelity score."""
    user_text = (
        f"Rubric:\n{json.dumps(_rubric_dict(rubric), indent=2)}\n\n"
        f"Agent summary:\n{agent_summary}\n"
    )
    response = llm.complete(
        system=JUDGE_SYSTEM_PROMPT,
        messages=[UserMessage(content=user_text)],
        tools=[JUDGE_TERMINATOR],
        max_tokens=500,
        tool_choice={"type": "tool", "name": "submit_judgment"},
    )
    if not response.tool_uses:
        return JudgeVerdict(
            agreement="disagree", score=1, reasoning="judge produced no tool call"
        )
    tu = response.tool_uses[0]
    inp = tu.input
    return JudgeVerdict(
        agreement=str(inp.get("agreement", "disagree")),  # type: ignore[arg-type]
        score=int(inp.get("score", 1)),
        reasoning=str(inp.get("reasoning", "")),
    )


def _rubric_dict(rubric: JudgeRubric) -> dict[str, object]:
    return {
        "control_id": rubric.control_id,
        "expected_coverage": rubric.expected_coverage,
        "must_mention": rubric.must_mention,
        "must_not_mention": rubric.must_not_mention,
    }
