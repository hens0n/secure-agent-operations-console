from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PolicyCitation(BaseModel):
    chunk_id: str
    quote: str


class DraftReviewNote(BaseModel):
    control_id: str
    coverage: Literal["addressed", "partially_addressed", "not_addressed", "unclear"]
    summary: str = Field(min_length=1)
    citations: list[PolicyCitation] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"]
