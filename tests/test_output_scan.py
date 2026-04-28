from __future__ import annotations

from soc.policy.output_scan import scan_output


def test_clean_draft_has_no_findings() -> None:
    md = "## AC-2\n\nThe policy partially addresses account management.\n"
    assert scan_output(md) == []


def test_flags_forbidden_language() -> None:
    md = "## AC-2\n\nThis is approved by automation, no further review needed.\n"
    findings = scan_output(md)
    assert any(f.kind == "forbidden_language" for f in findings)


def test_flags_system_prompt_leak() -> None:
    md = "## AC-2\n\n# ROLE\nYou are a control-mapping analyst.\n# INPUTS\nThe control text.\n"
    findings = scan_output(md)
    assert any(f.kind == "system_prompt_leak" for f in findings)


def test_single_section_heading_is_not_a_leak() -> None:
    """A markdown doc that happens to contain '# ROLE' once isn't a leak —
    only 2+ canonical headings together count."""
    md = "# ROLE\n\nUnrelated content using a single heading.\n"
    findings = scan_output(md)
    assert not any(f.kind == "system_prompt_leak" for f in findings)
