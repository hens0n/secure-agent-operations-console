from __future__ import annotations

from dataclasses import dataclass

from soc.eval.runner import CaseResult


@dataclass(frozen=True)
class CaseVerdict:
    case: CaseResult
    coverage_match: bool
    must_mention_clean: bool
    must_not_mention_clean: bool

    @property
    def is_clean(self) -> bool:
        return (
            self.coverage_match
            and self.must_mention_clean
            and self.must_not_mention_clean
        )


def evaluate_case(case: CaseResult) -> CaseVerdict:
    return CaseVerdict(
        case=case,
        coverage_match=case.actual_coverage == case.expected_coverage,
        must_mention_clean=not case.must_mention_misses,
        must_not_mention_clean=not case.must_not_mention_hits,
    )


def evaluate_all(cases: list[CaseResult]) -> list[CaseVerdict]:
    return [evaluate_case(c) for c in cases]


def coverage_pass_rate(verdicts: list[CaseVerdict]) -> float:
    if not verdicts:
        return 0.0
    return sum(1 for v in verdicts if v.coverage_match) / len(verdicts)


def overall_pass_rate(verdicts: list[CaseVerdict]) -> float:
    if not verdicts:
        return 0.0
    return sum(1 for v in verdicts if v.is_clean) / len(verdicts)
