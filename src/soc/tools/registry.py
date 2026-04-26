from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from soc.llm.types import ToolDefinition


@dataclass(frozen=True)
class RegisteredTool:
    definition: ToolDefinition
    fn: Callable[..., dict[str, Any]]


class ToolRegistry:
    """Holds the set of tools that the agent is permitted to call."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(self, tool: RegisteredTool) -> None:
        if tool.definition.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.definition.name}")
        self._tools[tool.definition.name] = tool

    def get(self, name: str) -> RegisteredTool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools.keys())

    def definitions(self) -> list[ToolDefinition]:
        return [t.definition for t in self._tools.values()]
