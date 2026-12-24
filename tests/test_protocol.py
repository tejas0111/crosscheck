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


def test_facts_are_projected_from_events():
    from crosscheck.events import EventStore

    store = EventStore()
    store.append("run_1", "claim.proposed", "analyst", {"value": 10.0, "method": "sql"})
    store.append(
        "run_1", "artifact.created", "tool:sql", {"kind": "sql_result", "artifact_id": "a"}
    )
    store.append("run_1", "challenge.issued", "verifier", {"value": 9.0, "method": "recompute"})
    store.append(
        "run_1", "artifact.created", "tool", {"kind": "recompute_result", "artifact_id": "b"}
    )
    store.append("run_1", "retry.requested", "protocol", {})
    store.append("run_1", "adjudication.ruled", "adjudicator", {"actionable": False})
    facts = RunFacts.from_events(store.read("run_1"), max_retries=2)
    assert facts.proposal_value == 10.0 and facts.challenge_value == 9.0
    assert facts.proposal_method == "sql" and facts.challenge_method == "recompute"
    assert facts.proposal_artifact == "a" and facts.challenge_artifact == "b"
    assert facts.retries == 1
    assert facts.no_actionable_ruling is True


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


def test_acceptance_cannot_bypass_a_challenge():
    with pytest.raises(ProtocolViolation, match="illegal transition"):
        transition(RunStatus.ADJUDICATING, RunStatus.ACCEPTED, facts())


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


def test_method_facts_come_from_artifacts_not_agent_labels():
    """An agent's word is not evidence: the artifact kind is what happened."""
    from crosscheck.events import EventStore

    store = EventStore()
    # Both agents *claim* different methods, but both artifacts are recompute results.
    store.append("run_1", "claim.proposed", "analyst", {"value": 10.0, "method": "sql"})
    store.append(
        "run_1",
        "artifact.created",
        "tool",
        {"kind": "recompute_result", "artifact_id": "a", "role": "proposal"},
    )
    store.append("run_1", "challenge.issued", "verifier", {"value": 10.0, "method": "recompute"})
    store.append(
        "run_1",
        "artifact.created",
        "tool",
        {"kind": "recompute_result", "artifact_id": "b", "role": "challenge"},
    )
    facts = RunFacts.from_events(store.read("run_1"), max_retries=2)
    assert facts.proposal_method == "recompute" and facts.challenge_method == "recompute"
    with pytest.raises(ProtocolViolation, match="different method"):
        transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, facts)


def test_record_artifact_derives_the_method_from_the_kind():
    f = RunFacts()
    f.record_artifact("proposal", "a", "sql_result")
    f.record_artifact("challenge", "b", "sql_result")
    assert f.proposal_method == "sql" and f.challenge_method == "sql"
    assert f.proposal_artifact == "a" and f.challenge_artifact == "b"


def test_artifact_kind_is_a_property_of_content():
    from crosscheck.protocol import artifact_kind

    sql = {"sql": "SELECT 1", "columns": ["n"], "rows": [[1]], "row_count": 1}
    recompute = {"method": "recompute", "metric": "revenue", "value": 97.0}
    assert artifact_kind(sql) == "sql_result"
    assert artifact_kind(recompute) == "recompute_result"
    assert artifact_kind({"steps": []}) is None


def test_a_cent_is_within_tolerance_even_when_the_float_is_not_exact():
    """100.01 - 100.0 is 0.010000000000005; that is still one cent."""
    from crosscheck.protocol import within_tolerance

    assert abs(100.01 - 100.0) > 0.01  # the trap itself
    assert within_tolerance(100.0, 100.01)
    assert within_tolerance(100.0, 100.02) is False
