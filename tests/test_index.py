from __future__ import annotations

from soc.retrieval.chunker import chunk_markdown
from soc.retrieval.index import TfidfIndex


def test_search_ranks_relevant_chunk_first() -> None:
    md = """# Policy

## Termination

On termination, IAM disables all accounts within 24 hours.

## Provisioning

All access requests must be approved by the manager.
"""
    idx = TfidfIndex(chunk_markdown("policy", md))
    hits = idx.search("account termination", top_k=2)
    assert hits, "expected at least one hit"
    assert "Termination" in hits[0].chunk.heading_path


def test_search_returns_empty_for_empty_index() -> None:
    idx = TfidfIndex([])
    assert idx.search("anything") == []
