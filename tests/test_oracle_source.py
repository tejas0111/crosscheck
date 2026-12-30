"""An independently extracted ledger/oracle dataset can veto an accepted answer."""

from __future__ import annotations

import copy

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore

QUESTION = "What was net revenue in Q3 for enterprise customers?"


def _different_extract(root) -> str:
    """A second extract of the same business with one extra Q3 enterprise item."""
    other = copy.deepcopy(demo_dataset())
    other.tables["order_items"].append(
        {"order_id": "O-9999", "qty": 2, "unit_price": 100.0, "product_id": "P"}
    )
    other.tables["orders"].append(
        {
            "order_id": "O-9999",
            "segment": "enterprise",
            "created_at": "2026-08-15",
            "status": "completed",
            "region": "NA",
        }
    )
    other.write_csvs(root / "oracle")
    return str(root / "oracle")


def test_independent_oracle_disagreement_prevents_a_receipt(tmp_path):
    oracle_path = _different_extract(tmp_path)
    settings = Settings(oracle_dataset=oracle_path)
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None
    assert runs.get_receipt(outcome.run_id) is None
    assert any(
        e.type == "run.escalated" and "oracle" in str(e.payload)
        for e in events.read(outcome.run_id)
    )


def test_require_oracle_policy_fails_receipt_verification_without_oracle():
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    checks = verify_receipt(receipt, demo_dataset(), require_oracle=True)
    assert any(c.name == "oracle.policy" and not c.ok for c in checks)


def test_receipt_labels_same_snapshot_assurance_without_oracle():
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    assert receipt.assurance == "same-snapshot"
    assert receipt.oracle_sha256 == ""
    assert receipt.external_truth is False


def test_receipt_labels_independent_source_assurance_with_oracle():
    """Receipt with an independent oracle must have external_truth=True."""
    import tempfile
    from pathlib import Path
    base = demo_dataset()
    with tempfile.TemporaryDirectory() as tmp:
        oracle_path = str(Path(tmp) / "oracle")
        base.write_csvs(Path(tmp) / "oracle")
        settings = Settings(oracle_dataset=oracle_path)
        events, runs = EventStore(), RunStore()
        outcome = Orchestrator(settings, events, runs).start(QUESTION, base, pace_ms=0)
        assert outcome.status is RunStatus.COMPLETED
        receipt = runs.get_receipt(outcome.run_id)
        assert receipt is not None
        assert receipt.assurance == "independent-source"
        assert receipt.oracle_sha256 == base.sha256()
        assert receipt.external_truth is True


def test_verify_receipt_external_truth_field():
    """Verify that external_truth is set correctly and provenance check passes."""
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    receipt = runs.get_receipt(outcome.run_id)
    checks = verify_receipt(receipt, demo_dataset())
    # The provenance check should pass when external_truth matches assurance
    provenance_checks = [c for c in checks if c.name == "provenance.fields"]
    assert len(provenance_checks) > 0
    # external_truth=False should be consistent with no oracle_sha256
    assert provenance_checks[0].ok


def test_require_oracle_fails_closed_without_an_oracle():
    """Strict governance mode refuses to certify from one loaded dataset alone."""
    events, runs = EventStore(), RunStore()
    settings = Settings(require_oracle=True)
    outcome = Orchestrator(settings, events, runs).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None
    assert runs.get_receipt(outcome.run_id) is None
    assert any(
        e.type == "run.escalated" and "oracle" in str(e.payload)
        for e in events.read(outcome.run_id)
    )


def test_matching_oracle_is_sealed_and_verified(tmp_path):
    base = demo_dataset()
    base.write_csvs(tmp_path / "oracle")
    oracle_path = str(tmp_path / "oracle")
    settings = Settings(oracle_dataset=oracle_path)
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(QUESTION, base, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    assert receipt.oracle_sha256 == base.sha256()
    assert receipt.assurance == "independent-source"
    checks = verify_receipt(receipt, base, oracle=base)
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]

    # A receipt demanding an oracle cannot verify without the oracle dataset.
    missing = verify_receipt(receipt, base, oracle=None)
    assert any(c.name == "oracle.present" and not c.ok for c in missing)
