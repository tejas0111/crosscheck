"""Operator attribution is sealed into the run's hash-chained event log."""

from __future__ import annotations

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore


def test_configured_actor_is_sealed_in_the_event_log_and_receipt():
    from crosscheck.orchestrator import Orchestrator

    settings = Settings(actor="finance-analyst-7")
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(
        "What was net revenue in Q3 for enterprise customers?", demo_dataset(), pace_ms=0
    )
    assert outcome.receipt is not None
    created = next(e for e in events.read(outcome.run_id) if e.type == "run.created")
    assert created.payload["actor"] == "finance-analyst-7"
    assert all(c.ok for c in verify_receipt(outcome.receipt, demo_dataset(), events=events))
    assert events.verify_chain(outcome.run_id) is True
