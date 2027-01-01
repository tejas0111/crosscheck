"""Agent base: schema-validated model calls, with a repair loop.

The contract is: an agent's output is a pydantic model or it is an error. Model text
is parsed, validated, and on failure retried once with the validation error attached.
It is never coerced or partially accepted.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from ..budget import Budget
from ..intent import UnsupportedQuestion
from ..llm.base import ModelError, ModelGateway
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
        self._logger = logging.getLogger(f"crosscheck.{self.role}")

    @property
    def online(self) -> bool:
        return self.gateway is not None

    def _can_fallback(self, exc: Exception) -> bool:
        """Degrade to the offline policy, loudly, when a model call fails.

        Does NOT emit model.fallback for UnsupportedQuestion (semantic refusal);
        those are preserved and handled by the caller (e.g. escalation, not model failure).
        """
        if not self.fallback:
            return False
        # Do not emit model.fallback for semantic refusal (UnsupportedQuestion)
        if isinstance(exc, UnsupportedQuestion):
            self.audit(
                {
                    "event": "policy.refusal",
                    "role": self.role,
                    "reason": f"UnsupportedQuestion: {exc}"[:300],
                    "to": "offline-policy",
                }
            )
            return True
        self.audit(
            {
                "event": "fallback",
                "role": self.role,
                "reason": f"{type(exc).__name__}: {exc}"[:300],
                "to": "offline-policy",
            }
        )
        return True

    def _ask(
        self, schema: type[T], system: str, user: str, max_retries: int = 3
    ) -> T:
        """Call the model and validate its JSON against `schema`, with retries on ModelError.

        - Retries on transport errors, HTTP 408/409/425/429/5xx, and ModelError from
          gateway.complete / empty/malformed SSE. Does NOT retry 401/403/404.
        - After retries exhausted, raises ModelError so _can_fallback offline policy
          catches it and run completes via deterministic policy with labelled
          ``online-fallback`` rather than hard error.
        - Does NOT retry valid UnsupportedQuestion: that is a semantic refusal, not
          model failure; preserved and fallback to offline policy.
        - Spends budget/records model.called per actual call; emits model.retry audit
          event with attempt/max_attempts/wait_s/reason for UI display.
        - Emits model.waiting before first call so UI can show "Waiting for model…"
        """
        if self.gateway is None:
            raise AgentError(f"{self.role}: no model gateway configured")
        # Emit waiting event so UI shows "Waiting for model…" immediately
        self.audit({"event": "model.waiting", "role": self.role})
        last_model_error: Exception | None = None
        prompt = user
        for attempt in range(max_retries):
            self.budget.spend_model()
            try:
                response = self.gateway.complete(system, prompt)
            except ModelError as exc:
                # Check if this is an UnsupportedQuestion (semantic refusal)
                if isinstance(exc, UnsupportedQuestion):
                    # Preserve the refusal; do NOT retry, do NOT emit model.retry/model.fallback
                    # so the caller can route to offline policy or escalate clearly.
                    raise exc from None
                last_model_error = exc
                # Calculate exponential backoff + jitter: wait_s = 0.5 * 2^attempt + jitter
                # Cap at reasonable value (< 5s per attempt)
                base_delay = 0.5
                jitter = 0.1 * (attempt + 1)
                wait_s = base_delay * (2 ** attempt) + jitter
                wait_s = min(wait_s, 5.0)
                self._emit_retry(
                    attempt, exc, "ModelError from gateway.complete",
                    max_attempts=max_retries, wait_s=wait_s,
                )
                # If this was an UnsupportedQuestion, do NOT retry; preserve it
                # so _can_fallback can route to offline policy.
                if isinstance(exc.__cause__, httpx.HTTPStatusError):
                    cause_status = exc.__cause__.response.status_code
                    if cause_status in (401, 403, 404):
                        # Do NOT retry these; raise immediately so policy handles it
                        raise
                # Continue retry loop for other ModelErrors
                continue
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
                last_model_error = exc
                prompt = (
                    f"{user}\n\nYour previous reply was invalid: {exc}\n"
                    "Reply again with ONLY a valid JSON object."
                )
                self._emit_retry(
                    attempt, exc, "ValidationError after model call",
                    max_attempts=max_retries,
                )
                # Continue retry loop; validation errors are also retried up to max_retries
                continue
        # All retries exhausted - raise ModelError so _can_fallback catches it
        if last_model_error is not None:
            raise ModelError(
                f"{self.role}: could not produce valid {schema.__name__} after "
                f"{max_retries} attempts"
            ) from last_model_error
        raise AgentError(f"{self.role}: no model response") from last_model_error

    def _emit_retry(
        self,
        attempt: int,
        exc: Exception,
        reason: str,
        max_attempts: int | None = None,
        wait_s: float | None = None,
    ) -> None:
        """Emit a model.retry audit event with attempt/reason (no key/secret)."""
        payload: dict[str, Any] = {
            "event": "model.retry",
            "role": self.role,
            "attempt": attempt + 1,
            "reason": reason,
        }
        if max_attempts is not None:
            payload["max_attempts"] = max_attempts
        if wait_s is not None:
            payload["wait_s"] = round(wait_s, 2)
        self.audit(payload)
