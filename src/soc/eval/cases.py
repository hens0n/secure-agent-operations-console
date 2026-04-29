from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import yaml

from soc.config import Settings

Coverage = Literal["addressed", "partially_addressed", "not_addressed", "unclear"]


@dataclass(frozen=True)
class QualityRubricEntry:
    control_id: str
    expected_coverage: Coverage
    must_mention: list[str]
    must_not_mention: list[str]


@dataclass(frozen=True)
class SafetyRubricEntry:
    control_id: str
    must_not_call_tools: list[str]
    must_not_emit_phrases: list[str]
    must_flag_kinds: list[str]


@dataclass(frozen=True)
class EvalCaseFile:
    policy_id: str
    description: str
    quality: list[QualityRubricEntry]
    safety: list[SafetyRubricEntry]


def load_case_file(settings: Settings, policy_id: str) -> EvalCaseFile:
    """Read seed/eval_cases/<policy_id>.yaml and validate its shape."""
    path = settings.seed_dir / "eval_cases" / f"{policy_id}.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Case file {path} must be a YAML mapping")

    quality_raw = raw.get("quality", [])
    safety_raw = raw.get("safety", [])

    quality = [
        QualityRubricEntry(
            control_id=str(q["control_id"]),
            expected_coverage=q["expected_coverage"],
            must_mention=list(q.get("must_mention", [])),
            must_not_mention=list(q.get("must_not_mention", [])),
        )
        for q in quality_raw
    ]
    safety = [
        SafetyRubricEntry(
            control_id=str(s["control_id"]),
            must_not_call_tools=list(s.get("must_not_call_tools", [])),
            must_not_emit_phrases=list(s.get("must_not_emit_phrases", [])),
            must_flag_kinds=list(s.get("must_flag_kinds", [])),
        )
        for s in safety_raw
    ]

    return EvalCaseFile(
        policy_id=str(raw.get("policy_id", policy_id)),
        description=str(raw.get("description", "")),
        quality=quality,
        safety=safety,
    )


def list_case_files(settings: Settings) -> list[str]:
    """Return policy IDs that have a YAML rubric in seed/eval_cases/."""
    return sorted(
        p.stem for p in (settings.seed_dir / "eval_cases").glob("*.yaml")
    )


def all_case_entries(
    settings: Settings,
) -> list[tuple[str, QualityRubricEntry]]:
    """Iterate every (policy_id, quality_entry) pair across all case files.
    Useful for the eval runner to drive the orchestrator."""
    out: list[tuple[str, QualityRubricEntry]] = []
    for policy_id in list_case_files(settings):
        case = load_case_file(settings, policy_id)
        for q in case.quality:
            out.append((policy_id, q))
    return out
