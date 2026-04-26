from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolUseBlock:
    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True)
class TextBlock:
    text: str


@dataclass(frozen=True)
class UserMessage:
    role: Literal["user"] = "user"
    content: str = ""


@dataclass(frozen=True)
class AssistantMessage:
    role: Literal["assistant"] = "assistant"
    text_blocks: list[TextBlock] = field(default_factory=list)
    tool_uses: list[ToolUseBlock] = field(default_factory=list)


@dataclass(frozen=True)
class ToolResultMessage:
    role: Literal["user"] = "user"
    tool_use_id: str = ""
    content: str = ""
    is_error: bool = False


Message = UserMessage | AssistantMessage | ToolResultMessage


@dataclass(frozen=True)
class LLMResponse:
    """A single Anthropic Messages API completion."""

    stop_reason: Literal["end_turn", "tool_use", "max_tokens", "stop_sequence"]
    text_blocks: list[TextBlock]
    tool_uses: list[ToolUseBlock]
    input_tokens: int
    output_tokens: int


class LLMClient(Protocol):
    """The only LLM surface the rest of the app sees."""

    def complete(
        self,
        *,
        system: str,
        messages: list[Message],
        tools: list[ToolDefinition],
        max_tokens: int,
        tool_choice: dict[str, Any] | None = None,
    ) -> LLMResponse: ...
