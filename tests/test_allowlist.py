from __future__ import annotations

from soc.policy.allowlist import ToolAllowlist


def test_default_allowlist_contains_two_tools_plus_terminator() -> None:
    allow = ToolAllowlist.default()
    assert allow.contains("search_policy")
    assert allow.contains("lookup_control")
    assert allow.contains("submit_review_note")  # terminator always allowed
    assert not allow.contains("shell_exec")
    assert not allow.contains("read_file")
