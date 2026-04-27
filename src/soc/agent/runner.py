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


@dataclass(frozen=True)
class AgentRunRequest:
    control_id: str
    system_prompt: str
    user_prompt: str
    max_iterations: int


def run_agent(
    *,
    request: AgentRunRequest,
    llm: LLMClient,
    registry: ToolRegistry,
) -> AgentRunResult:
    """Execute the inner bounded agent loop for one control.

    The loop terminates when the model calls `submit_review_note` with a payload
    that validates against `DraftReviewNote`, or when `max_iterations` is reached.
    Tool calls outside the allowlist are rejected via tool_result(is_error=True);
    they consume an iteration but do not abort the run.
    """
    tools: list[ToolDefinition] = [*registry.definitions(), TERMINATOR_DEFINITION]
    transcript: list[Message] = [UserMessage(content=request.user_prompt)]
    tool_calls: list[ToolCallRecord] = []
    blocked_tool_attempts: list[str] = []
    input_tokens = 0
    output_tokens = 0

    for iteration in range(request.max_iterations):
        response = llm.complete(
            system=request.system_prompt,
            messages=transcript,
            tools=tools,
            max_tokens=2048,
        )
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
                    iterations_used=iteration + 1,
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

    # Budget exhausted without a valid terminator
    return AgentRunResult(
        note=None,
        transcript=transcript,
        tool_calls=tool_calls,
        iterations_used=request.max_iterations,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        error="iteration_budget_exhausted",
        blocked_tool_attempts=blocked_tool_attempts,
    )
