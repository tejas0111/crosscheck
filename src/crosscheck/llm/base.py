"""The model boundary.

Crosscheck does not care which model you use. A gateway takes a system and user
message and returns text; the agent layer is responsible for validating that text
against a schema. The offline gateway is intentionally absent from this module -
offline behaviour is a *policy*, documented as such in each agent, not a fake model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class ModelError(RuntimeError):
    """The model could not be reached, or returned no usable text."""


@dataclass(frozen=True)
class ModelResponse:
    text: str
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class ModelGateway(Protocol):
    name: str

    def complete(self, system: str, user: str) -> ModelResponse: ...
