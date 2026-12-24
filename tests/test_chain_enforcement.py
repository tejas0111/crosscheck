"""Event-chain validity must be enforced on every path that certifies a receipt."""

from __future__ import annotations

from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore


def _tamper_claim_value(events: EventStore, run_id: str) -> None:
    """Rewrite a claim payload while leaving the event hash chain untouched."""
    with events._conn:  # noqa: SLF001 - deliberate tamper in a test
        events._conn.execute(  # noqa: SLF001
            "UPDATE events SET payload = ? WHERE run_id = ? AND type = 'claim.proposed' "
            "AND seq = (SELECT MIN(seq) FROM events WHERE run_id = ? AND type = 'claim.proposed')",
            ('{"value": 1.0, "claim": "tampered", "attempt": 0}', run_id, run_id),
        )


def test_verify_receipt_with_events_fails_on_a_broken_chain(tmp_path):
    db = str(tmp_path / "runs.db")
    events, runs = EventStore(db), RunStore(db)
    dataset = demo_dataset()
    outcome = Orchestrator(Settings(db_path=db), events, runs).start(
        "What was net revenue in Q3 for enterprise customers?", dataset, pace_ms=0
    )
    assert outcome.receipt is not None
    assert all(c.ok for c in verify_receipt(outcome.receipt, dataset, events=events))
    _tamper_claim_value(events, outcome.run_id)
    assert events.verify_chain(outcome.run_id) is False
    checks = verify_receipt(outcome.receipt, dataset, events=events)
    assert any(c.name == "events.chain-valid" and not c.ok for c in checks)


def test_resume_refuses_a_broken_event_chain(tmp_path):
    from crosscheck.models import RunStatus

    db = str(tmp_path / "runs.db")
    events, runs = EventStore(db), RunStore(db)
    outcome = Orchestrator(Settings(db_path=db), events, runs).start(
        "What was net revenue in Q3 for enterprise customers?",
        demo_dataset(),
        pace_ms=0,
    )
    _tamper_claim_value(events, outcome.run_id)
    resumed = Orchestrator(Settings(db_path=db), EventStore(db), runs).resume(
        outcome.run_id
    )
    assert resumed.status is RunStatus.FAILED
    assert resumed.answer is None


def test_api_verify_fails_closed_on_a_broken_chain(tmp_path):
    from dataclasses import replace

    db = str(tmp_path / "runs.db")
    events, runs = EventStore(db), RunStore(db)
    # Use the warehouse's registered seed name ("demo") as a real API run would.
    dataset = replace(demo_dataset(), name="demo")
    outcome = Orchestrator(Settings(db_path=db), events, runs).start(
        "What was net revenue in Q3 for enterprise customers?", dataset, pace_ms=0
    )
    _tamper_claim_value(events, outcome.run_id)
    app = create_app(Settings(db_path=db), events, runs)
    with TestClient(app) as client:
        detail = client.get(f"/api/runs/{outcome.run_id}").json()
        assert detail["chain_valid"] is False
        body = client.post(f"/api/runs/{outcome.run_id}/verify").json()
    app.state.manager.shutdown()
    assert body["ok"] is False
    assert any(c["name"] == "events.chain-valid" and not c["ok"] for c in body["checks"])
