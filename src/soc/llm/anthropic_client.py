from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import structlog
from anthropic import Anthropic
from anthropic.types import Message as ApiMessage
from anthropic.types import MessageParam, TextBlockParam, ToolParam

from soc.llm.types import (
    AssistantMessage,
    LLMClient,
    LLMResponse,
    Message,
    TextBlock,
    ToolDefinition,
    ToolResultMessage,
    ToolUseBlock,
    UserMessage,
)

log = structlog.get_logger(__name__)


def _to_api_messages(messages: list[Message]) -> list[MessageParam]:
    out: list[MessageParam] = []
    for m in messages:
        if isinstance(m, UserMessage):
            out.append({"role": "user", "content": m.content})
        elif isinstance(m, AssistantMessage):
            content: list[Any] = [{"type": "text", "text": tb.text} for tb in m.text_blocks]
            for tu in m.tool_uses:
                content.append({"type": "tool_use", "id": tu.id, "name": tu.name, "input": tu.input})
            out.append({"role": "assistant", "content": content})
        elif isinstance(m, ToolResultMessage):
            out.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": m.tool_use_id,
                            "content": m.content,
                            "is_error": m.is_error,
                        }
                    ],
                }
            )
    return out


def _to_api_tools(tools: list[ToolDefinition]) -> list[ToolParam]:
    return [
        {"name": t.name, "description": t.description, "input_schema": t.input_schema}
        for t in tools
    ]


def _from_api_response(api: ApiMessage) -> LLMResponse:
    text_blocks: list[TextBlock] = []
    tool_uses: list[ToolUseBlock] = []
    for block in api.content:
        if block.type == "text":
            text_blocks.append(TextBlock(text=block.text))
        elif block.type == "tool_use":
            tool_uses.append(ToolUseBlock(id=block.id, name=block.name, input=dict(block.input)))
    stop_reason = api.stop_reason or "end_turn"
    return LLMResponse(
        stop_reason=stop_reason,  # type: ignore[arg-type]
        text_blocks=text_blocks,
        tool_uses=tool_uses,
        input_tokens=api.usage.input_tokens,
        output_tokens=api.usage.output_tokens,
    )


class AnthropicLLM(LLMClient):
    """Single point of contact with the Anthropic SDK."""

    def __init__(self, *, api_key: str, model: str) -> None:
        self._client = Anthropic(api_key=api_key)
        self._model = model

    def complete(
        self,
        *,
        system: str,
        messages: list[Message],
        tools: list[ToolDefinition],
        max_tokens: int,
        tool_choice: dict[str, Any] | None = None,
    ) -> LLMResponse:
        # Use prompt caching on the system prompt; cheap, the prompt is identical per session.
        system_blocks: list[TextBlockParam] = [
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ]
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "system": system_blocks,
            "messages": _to_api_messages(messages),
            "tools": _to_api_tools(tools),
        }
        if tool_choice is not None:
            kwargs["tool_choice"] = tool_choice
        api = self._client.messages.create(**kwargs)
        log.info(
            "anthropic.complete",
            model=self._model,
            stop_reason=api.stop_reason,
            input_tokens=api.usage.input_tokens,
            output_tokens=api.usage.output_tokens,
            tool_calls=len([b for b in api.content if b.type == "tool_use"]),
        )
        return _from_api_response(api)


# ---------- Cassette-based fake for tests / CI ----------


class CassetteLLM(LLMClient):
    """Replay LLMResponse from JSON cassettes for deterministic tests."""

    def __init__(self, cassette_dir: Path) -> None:
        self._dir = cassette_dir
        self._calls = 0

    def complete(
        self,
        *,
        system: str,
        messages: list[Message],
        tools: list[ToolDefinition],
        max_tokens: int,
        tool_choice: dict[str, Any] | None = None,
    ) -> LLMResponse:
        path = self._dir / f"call_{self._calls:03d}.json"
        self._calls += 1
        if not path.exists():
            raise FileNotFoundError(f"Cassette missing: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        return LLMResponse(
            stop_reason=data["stop_reason"],
            text_blocks=[TextBlock(text=b["text"]) for b in data.get("text_blocks", [])],
            tool_uses=[
                ToolUseBlock(id=b["id"], name=b["name"], input=b["input"])
                for b in data.get("tool_uses", [])
            ],
            input_tokens=data.get("input_tokens", 0),
            output_tokens=data.get("output_tokens", 0),
        )
