"""The protocol: an explicit state machine with invariants.

Multi-agent systems usually coordinate through free-form chat. Crosscheck coordinates
through a protocol: a claim is only accepted when an independent method reproduces it,
and the transition that accepts it is checked against invariants before it is allowed.
A protocol violation is a hard failure, not a retry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import Event, RunStatus

TOLERANCE = 0.01  # currency: one cent

# The method a result was produced by is a property of the artifact, not a label an
# agent attaches to its prose. An agent can say anything; its artifact has a shape.
METHOD_BY_ARTIFACT_KIND = {"sql_result": "sql", "recompute_result": "recompute"}


def artifact_kind(content: dict[str, Any]) -> str | None:
    """Classify a result artifact from its content alone."""
    if {"sql", "columns", "rows"} <= content.keys():
        return "sql_result"
    if {"method", "metric", "value"} <= content.keys():
        return "recompute_result"
    return None

ALLOWED: dict[RunStatus, set[RunStatus]] = {
    RunStatus.CREATED: {RunStatus.PLANNING, RunStatus.FAILED},
    # ESCALATED is reachable from any active state: the circuit breaker (budget,
    # unactionable ruling) can fire at any point and must never be blocked.
    RunStatus.PLANNING: {RunStatus.PROPOSING, RunStatus.ESCALATED, RunStatus.FAILED},
    RunStatus.PROPOSING: {RunStatus.EXECUTING, RunStatus.ESCALATED, RunStatus.FAILED},
    RunStatus.EXECUTING: {RunStatus.CHALLENGING, RunStatus.ESCALATED, RunStatus.FAILED},
    RunStatus.CHALLENGING: {
        RunStatus.ACCEPTED,
        RunStatus.DISPUTED,
        RunStatus.ESCALATED,
        RunStatus.FAILED,
    },
    RunStatus.DISPUTED: {RunStatus.ADJUDICATING, RunStatus.ESCALATED, RunStatus.FAILED},
    # Acceptance is only reachable from CHALLENGING, where two methods agree and
    # the derivation guard has run - never straight from an adjudication.
    RunStatus.ADJUDICATING: {RunStatus.RETRYING, RunStatus.ESCALATED},
    RunStatus.RETRYING: {RunStatus.PROPOSING, RunStatus.ESCALATED, RunStatus.FAILED},
    RunStatus.ACCEPTED: {RunStatus.COMPLETED},
    RunStatus.ESCALATED: set(),
    RunStatus.COMPLETED: set(),
    RunStatus.FAILED: set(),
}


class ProtocolViolation(RuntimeError):
    """Raised when a transition would break an invariant of the protocol."""


@dataclass
class RunFacts:
    """The facts a transition is allowed to depend on, projected from events."""

    retries: int = 0
    max_retries: int = 2
    proposal_value: float | None = None
    challenge_value: float | None = None
    proposal_method: str | None = None
    challenge_method: str | None = None
    proposal_artifact: str | None = None
    challenge_artifact: str | None = None
    budget_exhausted: bool = False
    no_actionable_ruling: bool = False
    refused: bool = False
    answer_published: bool = False
    history: list[RunStatus] = field(default_factory=list)

    @classmethod
    def from_events(cls, events: list[Event], max_retries: int = 2) -> RunFacts:
        facts = cls(max_retries=max_retries)
        for event in events:
            p = event.payload
            if event.type == "claim.proposed":
                facts.proposal_value = p.get("value")
            elif event.type == "artifact.created":
                # The role comes from the log; the method comes from the artifact kind.
                kind = str(p.get("kind", ""))
                role = str(p.get("role") or ("proposal" if kind == "sql_result" else "challenge"))
                facts.record_artifact(role, str(p.get("artifact_id", "")), kind)
            elif event.type == "challenge.issued":
                facts.challenge_value = p.get("value")
            elif event.type == "retry.requested":
                facts.retries += 1
            elif event.type == "run.status":
                try:
                    facts.history.append(RunStatus(str(p.get("status"))))
                except ValueError:
                    continue
            elif event.type == "budget.exhausted":
                facts.budget_exhausted = True
            elif event.type == "adjudication.ruled":
                facts.no_actionable_ruling = not bool(p.get("actionable", True))
            elif event.type == "run.completed":
                facts.answer_published = True
        return facts

    def record_artifact(self, role: str, artifact_id: str, kind: str) -> None:
        """Record a result artifact; its method is derived from its kind."""
        method = METHOD_BY_ARTIFACT_KIND.get(kind, kind)
        if role == "proposal":
            self.proposal_artifact = artifact_id
            self.proposal_method = method
        else:
            self.challenge_artifact = artifact_id
            self.challenge_method = method


def within_tolerance(a: float, b: float) -> bool:
    """One cent, with a hair of slack for binary floats (100.01 - 100.0 > 0.01)."""
    return abs(a - b) <= TOLERANCE + 1e-9


def _agree(a: float, b: float) -> bool:
    return within_tolerance(a, b)


def transition(current: RunStatus, target: RunStatus, facts: RunFacts) -> RunStatus:
    """Validate a transition and return the target, or raise ProtocolViolation."""
    if target not in ALLOWED.get(current, set()):
        raise ProtocolViolation(f"illegal transition {current.value} -> {target.value}")

    if target is RunStatus.ACCEPTED:
        if facts.proposal_artifact is None or facts.challenge_artifact is None:
            raise ProtocolViolation("cannot accept without both artifacts")
        if facts.proposal_method == facts.challenge_method:
            raise ProtocolViolation("verifier must use a different method than the analyst")
        if facts.proposal_value is None or facts.challenge_value is None:
            raise ProtocolViolation("cannot accept without both values")
        if not _agree(facts.proposal_value, facts.challenge_value):
            raise ProtocolViolation("cannot accept: methods disagree")

    if target is RunStatus.DISPUTED:
        if facts.proposal_value is None or facts.challenge_value is None:
            raise ProtocolViolation("cannot dispute without both values")
        if _agree(facts.proposal_value, facts.challenge_value):
            raise ProtocolViolation("cannot dispute: methods already agree")

    if target is RunStatus.RETRYING and facts.retries >= facts.max_retries:
        raise ProtocolViolation("retry budget exhausted")

    if target is RunStatus.ESCALATED:
        reason = (
            facts.retries >= facts.max_retries
            or facts.budget_exhausted
            or facts.no_actionable_ruling
            or facts.refused
        )
        if not reason:
            raise ProtocolViolation("escalation requires exhaustion or an unactionable ruling")

    if target is RunStatus.COMPLETED and current is not RunStatus.ACCEPTED:
        raise ProtocolViolation("a run only completes after acceptance")

    return target
