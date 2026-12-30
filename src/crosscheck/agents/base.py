"""Agent base: schema-validated model calls, with a repair loop.

The contract is: an agent's output is a pydantic model or it is an error. Model text
is parsed, validated, and on failure retried once with the validation error attached.
It is never coerced or partially accepted.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from ..budget import Budget
from ..llm.base import ModelGateway
from ..tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from ..tools.registry import Toolbox

T = TypeVar("T", bound=BaseModel)


class AgentError(RuntimeError):
    """The agent could not produce a valid output."""


def extract_json(text: str) -> str:
    """Return the first balanced JSON object in the text."""
    start = text.find("{")
    if start < 0:
        raise AgentError("model output contains no JSON object")
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    raise AgentError("model output contains an unterminated JSON object")


class Agent:
    role: str = "agent"

    def __init__(
        self,
        gateway: ModelGateway | None,
        budget: Budget,
        toolbox: Toolbox,
        audit: Callable[[dict[str, Any]], None] | None = None,
        fallback: bool = False,
        tolerance: TolerancePolicy | None = None,
    ) -> None:
        self.gateway = gateway
        self.budget = budget
        self.toolbox = toolbox
        self.audit = audit or (lambda payload: None)
        self.fallback = fallback
        self.tolerance = tolerance or DEFAULT_TOLERANCE

    @property
    def online(self) -> bool:
        return self.gateway is not None

    def _can_fallback(self, exc: Exception) -> bool:
        """Degrade to the offline policy, loudly, when a model call fails."""
        if not self.fallback:
            return False
        self.audit(
            {
                "event": "fallback",
                "role": self.role,
                "reason": f"{type(exc).__name__}: {exc}"[:300],
                "to": "offline-policy",
            }
        )
        return True

    def _ask(self, schema: type[T], system: str, user: str) -> T:
        """Call the model and validate its JSON against `schema`, repairing once."""
        if self.gateway is None:
            raise AgentError(f"{self.role}: no model gateway configured")
        last_error: Exception | None = None
        prompt = user
        for attempt in range(2):
            self.budget.spend_model()
            response = self.gateway.complete(system, prompt)
            self.budget.record_tokens(response.total_tokens)
            self.audit(
                {
                    "role": self.role,
                    "model": response.model or self.gateway.name,
                    "tokens": response.total_tokens,
                    "attempt": attempt,
                }
            )
            try:
                return schema.model_validate_json(extract_json(response.text))
            except (ValidationError, AgentError) as exc:
                last_error = exc
                prompt = (
                    f"{user}\n\nYour previous reply was invalid: {exc}\n"
                    "Reply again with ONLY a valid JSON object."
                )
        raise AgentError(f"{self.role}: could not produce valid {schema.__name__}") from last_error
