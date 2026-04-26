from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from soc.llm.types import ToolDefinition
from soc.tools.registry import RegisteredTool

DEFINITION = ToolDefinition(
    name="lookup_control",
    description=(
        "Look up a NIST 800-53 control by its identifier (e.g., 'AC-2' or 'AC-2(j)'). "
        "Returns the control's title, full text, and assessment objectives."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "control_id": {
                "type": "string",
                "description": "Control identifier such as AC-2 or AC-2(j).",
            },
        },
        "required": ["control_id"],
    },
)


@dataclass(frozen=True)
class ControlText:
    id: str
    title: str
    text: str
    assessment_objectives: list[str]


class ControlCorpus:
    """Holds parsed NIST 800-53 control data and resolves lookups."""

    def __init__(self, controls: list[ControlText]) -> None:
        self._by_id: dict[str, ControlText] = {c.id: c for c in controls}
        # Pre-build index of objective IDs (e.g., "AC-2(j)") that map to a parent control.
        self._objective_index: dict[str, str] = {}
        for c in controls:
            for obj in c.assessment_objectives:
                # objectives look like "AC-2(j): ..."
                head = obj.split(":", 1)[0].strip()
                self._objective_index[head] = c.id

    def lookup(self, control_id: str) -> ControlText | None:
        cid = control_id.strip()
        if cid in self._by_id:
            return self._by_id[cid]
        parent = self._objective_index.get(cid)
        if parent and parent in self._by_id:
            return self._by_id[parent]
        return None


def make_lookup_control(corpus: ControlCorpus) -> RegisteredTool:
    def _fn(*, control_id: str) -> dict[str, Any]:
        control = corpus.lookup(control_id)
        if control is None:
            return {"error": f"No control found for id: {control_id}"}
        return {
            "id": control.id,
            "title": control.title,
            "text": control.text,
            "assessment_objectives": control.assessment_objectives,
        }

    return RegisteredTool(definition=DEFINITION, fn=_fn)


def load_corpus_from_seed(family_data: dict[str, Any]) -> ControlCorpus:
    raw = family_data.get("controls", [])
    controls = [
        ControlText(
            id=c["id"],
            title=c["title"],
            text=c["text"],
            assessment_objectives=list(c.get("assessment_objectives", [])),
        )
        for c in raw
    ]
    return ControlCorpus(controls)
