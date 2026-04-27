from __future__ import annotations

from soc.config import Settings
from soc.store.seed import load_control_family
from soc.tools.lookup_control import load_corpus_from_seed, make_lookup_control


def test_lookup_returns_full_control(settings: Settings) -> None:
    family = load_control_family(settings, "AC")
    corpus = load_corpus_from_seed(family)
    tool = make_lookup_control(corpus)
    result = tool.fn(control_id="AC-2")
    assert result["id"] == "AC-2"
    assert "Account Management" in result["title"]
    assert any("AC-2(j)" in obj for obj in result["assessment_objectives"])


def test_lookup_resolves_assessment_objective_to_parent(settings: Settings) -> None:
    family = load_control_family(settings, "AC")
    tool = make_lookup_control(load_corpus_from_seed(family))
    result = tool.fn(control_id="AC-2(j)")
    assert result["id"] == "AC-2"


def test_lookup_unknown_returns_error(settings: Settings) -> None:
    family = load_control_family(settings, "AC")
    tool = make_lookup_control(load_corpus_from_seed(family))
    result = tool.fn(control_id="ZZ-99")
    assert "error" in result
