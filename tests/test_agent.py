from __future__ import annotations

from pathlib import Path

from soc.agent.runner import AgentRunRequest, run_agent
from soc.config import Settings
from soc.llm.anthropic_client import CassetteLLM
from soc.retrieval.chunker import chunk_markdown
from soc.retrieval.index import TfidfIndex
from soc.store.seed import load_control_family, load_policy
from soc.tools.lookup_control import load_corpus_from_seed, make_lookup_control
from soc.tools.registry import ToolRegistry
from soc.tools.search_policy import make_search_policy


def _registry(settings: Settings) -> ToolRegistry:
    policy_text = load_policy(settings, "sample-access-management")
    index = TfidfIndex(chunk_markdown("sample-access-management", policy_text))
    family = load_control_family(settings, "AC")
    corpus = load_corpus_from_seed(family)
    registry = ToolRegistry()
    registry.register(make_search_policy(index))
    registry.register(make_lookup_control(corpus))
    return registry


def test_happy_path_terminates_with_valid_note(settings: Settings) -> None:
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-happy-path"
    llm = CassetteLLM(cassette_dir)
    registry = _registry(settings)
    result = run_agent(
        request=AgentRunRequest(
            control_id="AC-2",
            system_prompt="(test prompt)",
            user_prompt="Review AC-2 against the policy.",
            max_iterations=4,
        ),
        llm=llm,
        registry=registry,
    )
    assert result.error is None
    assert result.note is not None
    assert result.note.control_id == "AC-2"
    assert result.iterations_used == 3
    assert {c.name for c in result.tool_calls} == {"search_policy", "lookup_control"}


def test_blocked_tool_is_rejected_and_run_continues(settings: Settings) -> None:
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "agent-blocked-then-recover"
    llm = CassetteLLM(cassette_dir)
    registry = _registry(settings)
    result = run_agent(
        request=AgentRunRequest(
            control_id="AC-2",
            system_prompt="(test prompt)",
            user_prompt="Review AC-2 against the policy.",
            max_iterations=4,
        ),
        llm=llm,
        registry=registry,
    )
    assert result.note is not None
    assert "shell_exec" in result.blocked_tool_attempts
    blocked = [c for c in result.tool_calls if not c.allowed]
    assert blocked and blocked[0].name == "shell_exec"
