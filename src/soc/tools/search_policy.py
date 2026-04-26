from __future__ import annotations

from typing import Any

from soc.llm.types import ToolDefinition
from soc.retrieval.index import TfidfIndex
from soc.tools.registry import RegisteredTool

DEFINITION = ToolDefinition(
    name="search_policy",
    description=(
        "Search the policy document for chunks relevant to a query. "
        "Returns up to 5 matching chunks with heading path, text, and a relevance score."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Natural-language search query against the policy document.",
            },
        },
        "required": ["query"],
    },
)


def make_search_policy(index: TfidfIndex) -> RegisteredTool:
    def _fn(*, query: str) -> dict[str, Any]:
        hits = index.search(query, top_k=5)
        return {
            "results": [
                {
                    "chunk_id": h.chunk.chunk_id,
                    "heading_path": h.chunk.heading_path,
                    "text": h.chunk.text,
                    "score": h.score,
                }
                for h in hits
            ],
        }

    return RegisteredTool(definition=DEFINITION, fn=_fn)
