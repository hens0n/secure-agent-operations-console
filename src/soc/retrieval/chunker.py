from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    chunk_id: str  # e.g. "sample-access-management#3.2"
    heading_path: list[str]  # e.g. ["3. Account Provisioning", "3.2 ..."]
    text: str


_HEADING = re.compile(r"^(#{1,6})\s+(.+)$")


def chunk_markdown(doc_id: str, markdown: str) -> list[Chunk]:
    """Split a markdown document into chunks bounded by headings.

    Each contiguous block of non-heading lines belonging to the deepest heading
    becomes a chunk. The chunk_id is `<doc_id>#<deepest_heading_text>`.
    """
    chunks: list[Chunk] = []
    heading_stack: list[tuple[int, str]] = []  # (level, text)
    buffer: list[str] = []

    def flush() -> None:
        if not buffer:
            return
        text = "\n".join(buffer).strip()
        buffer.clear()
        if not text:
            return
        path = [t for _, t in heading_stack]
        deepest = path[-1] if path else "preface"
        # Use the deepest heading slug for the chunk id; fall back to an index.
        slug = re.sub(r"[^a-zA-Z0-9.\-]+", "-", deepest).strip("-").lower()
        chunk_id = f"{doc_id}#{slug or len(chunks)}"
        chunks.append(Chunk(chunk_id=chunk_id, heading_path=list(path), text=text))

    for line in markdown.splitlines():
        m = _HEADING.match(line)
        if m:
            flush()
            level = len(m.group(1))
            heading_text = m.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading_text))
            continue
        buffer.append(line)
    flush()
    return chunks
