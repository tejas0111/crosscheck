"""Dataset owners can pin the metric definitions they approve for verification.

With CROSSCHECK_APPROVED_DEFINITIONS set, a receipt whose versioned business
definition is not on the owner's list fails verification even though both
methods agreed and the hash chain is intact.
"""

from __future__ import annotations

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore


def test_receipt_definition_must_be_in_the_owner_approved_set():
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "What was net revenue in Q3 for enterprise customers?",
        demo_dataset(),
        pace_ms=0,
    )
    assert outcome.receipt is not None
    approved = {"revenue:booked-all-statuses-v1"}
    assert all(
        c.ok
        for c in verify_receipt(outcome.receipt, demo_dataset(), approved_definitions=approved)
    )
    strict = {"revenue:completed-only-v1"}
    checks = verify_receipt(outcome.receipt, demo_dataset(), approved_definitions=strict)
    assert any(c.name == "definition.approved" and not c.ok for c in checks)


def test_approved_definitions_setting_parses_a_comma_separated_list():
    settings = Settings(
        approved_definitions="revenue:completed-only-v1, mrr:latest-subscription-row-v1"
    )
    assert settings.approved_definition_set() == {
        "revenue:completed-only-v1",
        "mrr:latest-subscription-row-v1",
    }
    assert Settings().approved_definition_set() == set()
