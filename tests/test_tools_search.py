from __future__ import annotations

from soc.retrieval.chunker import chunk_markdown
from soc.retrieval.index import TfidfIndex
from soc.tools.registry import ToolRegistry
from soc.tools.search_policy import DEFINITION, make_search_policy


def test_search_policy_returns_relevant_chunks() -> None:
    md = """# Policy

## Termination

On termination, IAM disables all accounts within 24 hours.
"""
    tool = make_search_policy(TfidfIndex(chunk_markdown("policy", md)))
    result = tool.fn(query="termination")
    assert result["results"], "expected hits"
    assert "Termination" in result["results"][0]["heading_path"]


def test_registry_rejects_duplicate_registration() -> None:
    registry = ToolRegistry()
    tool = make_search_policy(TfidfIndex([]))
    registry.register(tool)
    try:
        registry.register(tool)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError on duplicate")


def test_registry_exposes_names_and_definitions() -> None:
    registry = ToolRegistry()
    registry.register(make_search_policy(TfidfIndex([])))
    assert registry.names() == [DEFINITION.name]
    assert registry.definitions()[0].name == DEFINITION.name
