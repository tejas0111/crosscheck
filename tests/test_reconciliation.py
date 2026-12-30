"""Externally owned reconciliation totals can veto a shared wrong definition."""

from __future__ import annotations

import json

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.reconciliation import load_reconciliation
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric

QUESTION = "What was net revenue in Q3 for enterprise customers?"
FILTERS = {
    "segment": "enterprise",
    "start": "2026-07-01",
    "end": "2026-09-30",
}


def _write(path, dataset, expected: float):
    path.write_text(
        json.dumps(
            {
                dataset.sha256(): [
                    {"metric": "revenue", "filters": FILTERS, "expected": expected}
                ]
            }
        )
    )


def test_external_reconciliation_vetoes_a_shared_wrong_definition(tmp_path):
    dataset = demo_dataset()
    certified = recompute_metric(dataset, metric="revenue", **FILTERS)["value"] + 1234.56
    path = tmp_path / "gl-totals.json"
    _write(path, dataset, certified)
    settings = Settings(reconciliation_path=str(path))
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(QUESTION, dataset, pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None
    assert runs.get_receipt(outcome.run_id) is None
    assert any(
        e.type == "run.escalated" and "reconciliation" in str(e.payload)
        for e in events.read(outcome.run_id)
    )


def test_matching_reconciliation_seals_a_verifiable_receipt(tmp_path):
    dataset = demo_dataset()
    certified = recompute_metric(dataset, metric="revenue", **FILTERS)["value"]
    path = tmp_path / "gl-totals.json"
    _write(path, dataset, certified)
    settings = Settings(reconciliation_path=str(path))
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(QUESTION, dataset, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    assert receipt.external_truth is True
    checks = verify_receipt(
        receipt, dataset, reconciliation=load_reconciliation(str(path))
    )
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]

    # Changing the configured control total later does not rewrite the expectation
    # sealed in the receipt issued under the old total ...
    _write(path, dataset, certified + 1.0)
    checks = verify_receipt(
        receipt, dataset, reconciliation=load_reconciliation(str(path))
    )
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
    sealed = next(c for c in checks if c.name == "reconciliation.external")
    assert "sealed labelled control total" in sealed.detail
    # A legacy receipt with no field and no sealed expectation is never checked against
    # later config.
    legacy = receipt.model_copy(
        update={"reconciliation_expected": None, "external_truth": None}
    ).sealed()
    legacy_checks = verify_receipt(
        legacy, dataset, reconciliation=load_reconciliation(str(path))
    )
    assert all(c.ok for c in legacy_checks)
    assert not any(c.name == "reconciliation.external" for c in legacy_checks)
    # ... but a new run under the changed total is blocked.
    later = Orchestrator(Settings(reconciliation_path=str(path)), EventStore(), RunStore()).start(
        QUESTION, dataset, pace_ms=0
    )
    assert later.status is RunStatus.ESCALATED and later.answer is None


def test_shipped_ledger_scenario_blocks_midmarket_but_not_enterprise():
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "config" / "reconciliation.example.json"
    settings = Settings(reconciliation_path=str(path))
    mid_events, mid_runs = EventStore(), RunStore()
    mid = Orchestrator(settings, mid_events, mid_runs).start(
        "What was net revenue in Q3 for completed midmarket customers?",
        demo_dataset(),
        pace_ms=0,
    )
    assert mid.status is RunStatus.ESCALATED
    assert mid.answer is None and mid_runs.get_receipt(mid.run_id) is None
    assert any(
        e.type == "run.escalated" and "reconciliation" in str(e.payload)
        for e in mid_events.read(mid.run_id)
    )
    ent = Orchestrator(settings, EventStore(), RunStore()).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    assert ent.status is RunStatus.COMPLETED and ent.receipt is not None
    checks = verify_receipt(
        ent.receipt, demo_dataset(), reconciliation=load_reconciliation(str(path))
    )
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
    # The control targets a unique slice; generic segment rankings still verify.
    ranked = Orchestrator(settings, EventStore(), RunStore()).start_all(
        "Which customer segment had the highest net revenue in Q3?",
        demo_dataset(),
        pace_ms=0,
    )
    assert len(ranked) == 3 and all(o.status is RunStatus.COMPLETED for o in ranked)
