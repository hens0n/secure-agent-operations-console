from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Literal

QuotaKind = Literal["iterations", "tokens", "wall_clock"]


@dataclass
class Budget:
    """Mutable per-control budget tracker. The agent runner queries it
    after each LLM call and breaks the loop when any dimension is
    exceeded."""

    max_iterations: int
    max_tokens: int
    max_wall_clock_seconds: float

    iterations_used: int = 0
    tokens_used: int = 0
    started_at: float = field(default_factory=time.monotonic)

    def record(self, *, iterations: int = 0, tokens: int = 0) -> None:
        self.iterations_used += iterations
        self.tokens_used += tokens

    def exceeded(self) -> QuotaKind | None:
        if self.iterations_used >= self.max_iterations:
            return "iterations"
        if self.tokens_used >= self.max_tokens:
            return "tokens"
        if (time.monotonic() - self.started_at) >= self.max_wall_clock_seconds:
            return "wall_clock"
        return None
