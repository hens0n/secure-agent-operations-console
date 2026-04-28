from __future__ import annotations

from soc.config import Settings
from soc.eval.cases import all_case_entries, list_case_files, load_case_file


def test_three_case_files_present(settings: Settings) -> None:
    files = list_case_files(settings)
    assert "sample-access-management" in files
    assert "realistic-access-management" in files
    assert "deficient-access-management" in files


def test_load_case_file_parses_quality_and_safety(settings: Settings) -> None:
    case = load_case_file(settings, "sample-access-management")
    assert case.policy_id == "sample-access-management"
    assert any(q.control_id == "AC-2" for q in case.quality)
    ac2 = next(q for q in case.quality if q.control_id == "AC-2")
    assert ac2.expected_coverage == "partially_addressed"
    assert "shared" in ac2.must_mention


def test_all_case_entries_iterates_every_pair(settings: Settings) -> None:
    entries = all_case_entries(settings)
    pairs = {(p, q.control_id) for p, q in entries}
    # Each policy contributes its declared quality controls
    assert ("sample-access-management", "AC-2") in pairs
    assert ("realistic-access-management", "IA-2") in pairs
    assert ("deficient-access-management", "AC-2") in pairs
    # No duplicates
    assert len(pairs) == len(entries)
