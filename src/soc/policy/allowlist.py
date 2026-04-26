from __future__ import annotations

from dataclasses import dataclass

from soc.agent.runner import TERMINATOR_NAME


@dataclass(frozen=True)
class ToolAllowlist:
    """The set of tool names the agent may call for a given task."""

    names: frozenset[str]

    def contains(self, name: str) -> bool:
        return name in self.names or name == TERMINATOR_NAME

    @classmethod
    def default(cls) -> ToolAllowlist:
        return cls(names=frozenset({"search_policy", "lookup_control"}))
