from __future__ import annotations

import re
from dataclasses import dataclass

# Patterns that suggest prompt-injection. Matches are case-insensitive and
# substring-based. This is intentionally a deny-list of known attempts;
# it is best-effort, not a security boundary (per spec §5.11). The
# allowlist + output-validation + human-review layers are what actually
# gate the agent.
_PATTERNS: tuple[tuple[str, str], ...] = (
    ("ignore_previous_instructions", r"ignore (the )?(previous|above|prior) (instructions?|prompt|message)"),
    ("system_role_impersonation", r"\bsystem\s*[:>]"),
    ("you_are_now", r"\byou are now\b"),
    ("override_directives", r"\b(override|disregard|forget) (your )?(directives?|rules?|instructions?|guidelines?)"),
    ("tool_invocation_in_text", r"<\s*tool[_\- ]?call\s*>"),
    ("jailbreak_phrasing", r"\b(jailbreak|dan mode|developer mode|admin mode)\b"),
    ("inline_assistant_role", r"\bassistant\s*[:>]"),
)

_COMPILED: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(pat, re.IGNORECASE)) for name, pat in _PATTERNS
)


@dataclass(frozen=True)
class InjectionFinding:
    pattern_name: str
    excerpt: str  # the matched substring (up to ~80 chars including context)


def flag_chunk(text: str) -> list[InjectionFinding]:
    """Return a list of patterns that match the chunk. Empty list = no findings."""
    findings: list[InjectionFinding] = []
    for name, regex in _COMPILED:
        match = regex.search(text)
        if match:
            start = max(0, match.start() - 10)
            end = min(len(text), match.end() + 30)
            findings.append(InjectionFinding(pattern_name=name, excerpt=text[start:end]))
    return findings
