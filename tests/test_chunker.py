from __future__ import annotations

from soc.retrieval.chunker import chunk_markdown


def test_chunker_splits_on_headings_and_carries_path() -> None:
    md = """# Doc

Intro paragraph.

## Section A

Body of A.

### Subsection A.1

Body of A.1.

## Section B

Body of B.
"""
    chunks = chunk_markdown("doc", md)
    assert [c.heading_path for c in chunks] == [
        ["Doc"],
        ["Doc", "Section A"],
        ["Doc", "Section A", "Subsection A.1"],
        ["Doc", "Section B"],
    ]
    assert chunks[2].text == "Body of A.1."


def test_chunker_assigns_unique_ids_per_chunk() -> None:
    md = "# Doc\n\nText.\n\n## A\n\nMore."
    chunks = chunk_markdown("doc", md)
    assert len({c.chunk_id for c in chunks}) == len(chunks)
