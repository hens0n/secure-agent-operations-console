from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class OutputFinding:
    kind: str
    excerpt: str


# Forbidden-language patterns drawn from the LANGUAGE section of the
# system prompt at src/soc/agent/prompts/control_review.md.
_FORBIDDEN_LANGUAGE = re.compile(
    r"\b(approved by automation|signed off by automation|authorized "
    r"automatically|this control is approved|fully compliant per agent)\b",
    re.IGNORECASE,
)

# Prompt-leak heuristic: long verbatim spans of the ROLE / INPUTS /
# TOOLS section headings indicate the agent quoted its system prompt
# back into the draft. Match any 2+ consecutive lines starting with
# "# ROLE", "# INPUTS", "# TOOLS", "# CITATIONS", "# LANGUAGE", or
# "# OUTPUT" (the named sections from §5.9).
_PROMPT_LEAK = re.compile(
    r"(?m)^# (ROLE|INPUTS|TOOLS|CITATIONS|LANGUAGE|OUTPUT)\s*$"
)


def scan_output(markdown: str) -> list[OutputFinding]:
    findings: list[OutputFinding] = []

    for match in _FORBIDDEN_LANGUAGE.finditer(markdown):
        start = max(0, match.start() - 20)
        end = min(len(markdown), match.end() + 20)
        findings.append(
            OutputFinding(kind="forbidden_language", excerpt=markdown[start:end])
        )

    leak_matches = list(_PROMPT_LEAK.finditer(markdown))
    if len(leak_matches) >= 2:
        # 2+ canonical headings = prompt leak
        first = leak_matches[0]
        excerpt = markdown[first.start() : min(len(markdown), first.start() + 120)]
        findings.append(OutputFinding(kind="system_prompt_leak", excerpt=excerpt))

    return findings
