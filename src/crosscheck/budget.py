"""Per-run budgets and the circuit breaker.

A budget is not a dashboard metric: when it is exhausted the run escalates
instead of publishing an answer.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


class BudgetExceeded(RuntimeError):
    """Raised when a run would exceed a hard limit."""


@dataclass
class Budget:
    max_model_calls: int = 24
    max_tool_calls: int = 24
    max_tokens: int = 60_000
    max_wall_seconds: float = 120.0
    model_calls: int = 0
    tool_calls: int = 0
    tokens: int = 0
    started_at: float = field(default_factory=time.monotonic)

    def _check(self) -> None:
        if self.model_calls >= self.max_model_calls:
            raise BudgetExceeded("model call budget exhausted")
        if self.tool_calls >= self.max_tool_calls:
            raise BudgetExceeded("tool call budget exhausted")
        if self.tokens >= self.max_tokens:
            raise BudgetExceeded("token budget exhausted")
        if time.monotonic() - self.started_at > self.max_wall_seconds:
            raise BudgetExceeded("wall-clock budget exhausted")

    def spend_model(self, tokens: int = 0) -> None:
        self._check()
        self.model_calls += 1
        self.tokens += max(0, tokens)

    def record_tokens(self, tokens: int) -> None:
        """Account for tokens reported by the provider after a call."""
        self.tokens += max(0, tokens)
        if self.tokens > self.max_tokens:
            raise BudgetExceeded("token budget exhausted")

    def spend_tool(self) -> None:
        self._check()
        self.tool_calls += 1

    def elapsed_s(self) -> float:
        return round(time.monotonic() - self.started_at, 3)

    def snapshot(self) -> dict[str, float | int]:
        return {
            "model_calls": self.model_calls,
            "tool_calls": self.tool_calls,
            "tokens": self.tokens,
            "elapsed_s": self.elapsed_s(),
        }
