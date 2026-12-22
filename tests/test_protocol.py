"""The protocol is the product: every rule gets a test."""

from __future__ import annotations

import pytest

from crosscheck.models import RunStatus
from crosscheck.protocol import ProtocolViolation, RunFacts, transition


def facts(**kwargs) -> RunFacts:
    base = RunFacts(
        proposal_value=100.0,
        challenge_value=100.0,
        proposal_method="sql",
        challenge_method="recompute",
        proposal_artifact="art_a",
        challenge_artifact="art_b",
    )
    for key, value in kwargs.items():
        setattr(base, key, value)
    return base


def test_happy_path_transitions():
    f = facts()
    assert transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, f) is RunStatus.ACCEPTED
    assert transition(RunStatus.ACCEPTED, RunStatus.COMPLETED, f) is RunStatus.COMPLETED


def test_illegal_transition_rejected():
    with pytest.raises(ProtocolViolation):
        transition(RunStatus.CREATED, RunStatus.ACCEPTED, facts())


def test_cannot_accept_without_artifacts():
    with pytest.raises(ProtocolViolation, match="both artifacts"):
        transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, facts(challenge_artifact=None))


def test_cannot_accept_with_the_same_method():
    with pytest.raises(ProtocolViolation, match="different method"):
        transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, facts(challenge_method="sql"))


def test_cannot_accept_when_values_disagree():
    with pytest.raises(ProtocolViolation, match="disagree"):
        transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, facts(challenge_value=99.0))


def test_cannot_dispute_when_values_agree():
    with pytest.raises(ProtocolViolation, match="already agree"):
        transition(RunStatus.CHALLENGING, RunStatus.DISPUTED, facts())


def test_can_dispute_when_values_differ():
    f = facts(challenge_value=90.0)
    assert transition(RunStatus.CHALLENGING, RunStatus.DISPUTED, f) is RunStatus.DISPUTED


def test_retry_budget_enforced():
    with pytest.raises(ProtocolViolation, match="retry budget"):
        transition(RunStatus.ADJUDICATING, RunStatus.RETRYING, facts(retries=2, max_retries=2))


def test_escalation_requires_a_reason():
    with pytest.raises(ProtocolViolation, match="escalation requires"):
        transition(RunStatus.ADJUDICATING, RunStatus.ESCALATED, facts())


def test_escalation_allowed_on_budget():
    f = facts(budget_exhausted=True)
    assert transition(RunStatus.ADJUDICATING, RunStatus.ESCALATED, f) is RunStatus.ESCALATED


def test_escalation_allowed_from_active_state_on_budget():
    f = facts(budget_exhausted=True)
    assert transition(RunStatus.PROPOSING, RunStatus.ESCALATED, f) is RunStatus.ESCALATED


def test_escalated_is_terminal():
    with pytest.raises(ProtocolViolation):
        transition(RunStatus.ESCALATED, RunStatus.COMPLETED, facts())


def test_cannot_complete_without_acceptance():
    with pytest.raises(ProtocolViolation):
        transition(RunStatus.DISPUTED, RunStatus.COMPLETED, facts())


def test_tolerance_is_currency_precision():
    f = facts(proposal_value=100.0, challenge_value=100.005)
    assert transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, f) is RunStatus.ACCEPTED
