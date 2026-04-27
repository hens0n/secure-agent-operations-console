from __future__ import annotations

from pathlib import Path

from soc.llm.anthropic_client import CassetteLLM
from soc.llm.types import UserMessage


def test_cassette_llm_returns_recorded_response() -> None:
    cassette_dir = Path(__file__).parent / "fixtures" / "anthropic" / "llm-smoke"
    llm = CassetteLLM(cassette_dir)
    response = llm.complete(
        system="hello",
        messages=[UserMessage(content="hi")],
        tools=[],
        max_tokens=50,
    )
    assert response.stop_reason == "end_turn"
    assert response.text_blocks[0].text == "Hello, world."
    assert response.input_tokens == 10
