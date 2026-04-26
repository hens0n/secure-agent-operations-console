from __future__ import annotations

from soc.agent.prompts.loader import load_prompt


def test_control_review_prompt_has_required_sections() -> None:
    prompt = load_prompt("control_review")
    for section in ["# ROLE", "# INPUTS", "# TOOLS", "# CITATIONS", "# LANGUAGE", "# OUTPUT"]:
        assert section in prompt, f"missing section: {section}"


def test_prompt_forbids_authoritative_language() -> None:
    prompt = load_prompt("control_review")
    # The prompt itself names the forbidden words; this guards against
    # someone "fixing" the prompt by deleting the LANGUAGE section.
    assert "approved" in prompt
    assert "authoritative" in prompt
