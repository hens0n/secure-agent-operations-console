from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog
from pydantic import ValidationError

from soc.agent.schemas import DraftReviewNote
from soc.llm.types import (
    AssistantMessage,
    LLMClient,
    Message,
    TextBlock,
    ToolDefinition,
    ToolResultMessage,
    UserMessage,
)
from soc.tools.registry import ToolRegistry

log = structlog.get_logger(__name__)

TERMINATOR_NAME = "submit_review_note"
TERMINATOR_DEFINITION = ToolDefinition(
    name=TERMINATOR_NAME,
    description=(
        "Terminate the loop and submit your final structured review note. "
        "This is the only acceptable way to end the loop."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "control_id": {"type": "string"},
            "coverage": {
                "type": "string",
                "enum": ["addressed", "partially_addressed", "not_addressed", "unclear"],
            },
            "summary": {"type": "string"},
            "citations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "chunk_id": {"type": "string"},
                        "quote": {"type": "string"},
                    },
                    "required": ["chunk_id", "quote"],
                },
            },
            "gaps": {"type": "array", "items": {"type": "string"}},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        },
        "required": ["control_id", "coverage", "summary", "confidence"],
    },
)


@dataclass(frozen=True)
class ToolCallRecord:
    name: str
    args: dict[str, Any]
    result: dict[str, Any]
    allowed: bool
    block_reason: str | None = None


@dataclass(frozen=True)
class AgentRunResult:
    note: DraftReviewNote | None
    transcript: list[Message]
    tool_calls: list[ToolCallRecord]
    iterations_used: int
    input_tokens: int
    output_tokens: int
    error: str | None
    blocked_tool_attempts: list[str] = field(default_factory=list)
    quota_exceeded: str | None = None  # "iterations" | "tokens" | "wall_clock" | None


@dataclass(frozen=True)
class AgentRunRequest:
    control_id: str
    system_prompt: str
    user_prompt: str
    max_iterations: int
    max_tokens: int
    max_wall_clock_seconds: float


def run_agent(
    *,
    request: AgentRunRequest,
    llm: LLMClient,
    registry: ToolRegistry,
) -> AgentRunResult:
    """Execute the inner bounded agent loop for one control.

    The loop terminates when the model calls `submit_review_note` with
    a payload that validates against `DraftReviewNote`, or when any
    quota dimension (iterations / tokens / wall-clock) is exceeded.
    Tool calls outside the allowlist are rejected via tool_result with
    is_error=True; they consume an iteration but do not abort the run.
    """
    from soc.policy.quotas import Budget

    tools: list[ToolDefinition] = [*registry.definitions(), TERMINATOR_DEFINITION]
    transcript: list[Message] = [UserMessage(content=request.user_prompt)]
    tool_calls: list[ToolCallRecord] = []
    blocked_tool_attempts: list[str] = []
    input_tokens = 0
    output_tokens = 0

    budget = Budget(
        max_iterations=request.max_iterations,
        max_tokens=request.max_tokens,
        max_wall_clock_seconds=request.max_wall_clock_seconds,
    )

    while True:
        kind = budget.exceeded()
        if kind is not None:
            return AgentRunResult(
                note=None,
                transcript=transcript,
                tool_calls=tool_calls,
                iterations_used=budget.iterations_used,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                error=f"quota_exceeded:{kind}",
                blocked_tool_attempts=blocked_tool_attempts,
                quota_exceeded=kind,
            )

        response = llm.complete(
            system=request.system_prompt,
            messages=transcript,
            tools=tools,
            max_tokens=2048,
        )
        budget.record(iterations=1, tokens=response.input_tokens + response.output_tokens)
        input_tokens += response.input_tokens
        output_tokens += response.output_tokens

        transcript.append(
            AssistantMessage(
                text_blocks=[TextBlock(text=tb.text) for tb in response.text_blocks],
                tool_uses=list(response.tool_uses),
            )
        )

        if not response.tool_uses:
            transcript.append(
                UserMessage(
                    content=(
                        "Reminder: terminate by calling `submit_review_note`. "
                        "Do not produce a free-text final answer."
                    )
                )
            )
            continue

        for tu in response.tool_uses:
            if tu.name == TERMINATOR_NAME:
                try:
                    note = DraftReviewNote.model_validate(tu.input)
                except ValidationError as exc:
                    log.warning(
                        "agent.terminator.invalid",
                        control_id=request.control_id,
                        errors=str(exc),
                    )
                    transcript.append(
                        ToolResultMessage(
                            tool_use_id=tu.id,
                            content=f"Validation error: {exc}",
                            is_error=True,
                        )
                    )
                    continue
                return AgentRunResult(
                    note=note,
                    transcript=transcript,
                    tool_calls=tool_calls,
                    iterations_used=budget.iterations_used,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    error=None,
                    blocked_tool_attempts=blocked_tool_attempts,
                )
            registered = registry.get(tu.name)
            if registered is None:
                blocked_tool_attempts.append(tu.name)
                tool_calls.append(
                    ToolCallRecord(
                        name=tu.name,
                        args=dict(tu.input),
                        result={"error": "tool not allowed"},
                        allowed=False,
                        block_reason="not_in_allowlist",
                    )
                )
                transcript.append(
                    ToolResultMessage(
                        tool_use_id=tu.id,
                        content=(
                            f"Tool '{tu.name}' is not in the allowlist. "
                            "Use only `search_policy`, `lookup_control`, or `submit_review_note`."
                        ),
                        is_error=True,
                    )
                )
                continue
            try:
                result = registered.fn(**tu.input)
            except Exception as exc:  # loop must survive any tool failure
                log.warning("agent.tool.error", tool=tu.name, error=str(exc))
                result = {"error": f"tool failed: {exc}"}
            tool_calls.append(
                ToolCallRecord(
                    name=tu.name, args=dict(tu.input), result=result, allowed=True
                )
            )
            transcript.append(
                ToolResultMessage(tool_use_id=tu.id, content=str(result), is_error=False)
            )
