"""Exercise the shipped ticket contracts against the CSV a judge can run."""

import subprocess
import sys
from pathlib import Path

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import load_dataset
from crosscheck.events import EventStore
from crosscheck.intent import named_metrics
from crosscheck.metric_contracts import load_contracts
from crosscheck.metrics import pack_for, unregister_metric
from crosscheck.models import Receipt, RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric

CONTRACTS = "config/metrics.example.json"
DATASET = "data/tickets-demo"


@pytest.fixture
def tickets():
    names = load_contracts(CONTRACTS)
    try:
        yield load_dataset(Path(DATASET))
    finally:
        for name in names:
            unregister_metric(name)


def _assert_verified(receipt, dataset, metric, expected):
    assert receipt.metric == metric
    independent = recompute_metric(dataset, metric, **receipt.filters)
    assert receipt.answer.value == independent["value"] == expected
    checks = verify_receipt(receipt, dataset)
    assert checks and all(c.ok for c in checks), [c.line() for c in checks if not c.ok]


def test_open_tickets_cli(tickets, tmp_path, monkeypatch):
    question = "How many open tickets in Q3 for enterprise customers?"
    db = str(tmp_path / "runs.db")
    monkeypatch.setenv("CROSSCHECK_DB", db)
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", str(tmp_path / "var"))
    monkeypatch.setenv("CROSSCHECK_METRIC_CONTRACTS", CONTRACTS)
    # Settings captures the environment at import, so start a fresh CLI process.
    result = subprocess.run(
        [sys.executable, "-m", "crosscheck.cli", "run", question, "--dataset", DATASET, "--json"],
        capture_output=True, text=True, check=True,
    )
    receipt = Receipt.model_validate_json(result.stdout)
    assert RunStore(db).get_run(receipt.run_id)["status"] == RunStatus.COMPLETED.value
    _assert_verified(receipt, tickets, "open_tickets", 4)


@pytest.fixture
def orchestrator(tmp_path, tickets):
    settings = Settings(data_dir=str(tmp_path), metric_contracts="").ensure_duckdb(tickets)
    return Orchestrator(settings, EventStore(), RunStore())


def test_support_hours_with_hours_pack_selected(tickets, orchestrator):
    # Contracts sharing the tickets table coalesce into one pack.
    question = "What were the support hours in Q3 for smb customers?"
    assert named_metrics(question, pack_for(tickets.table_names).metrics) == ["support_hours"]
    outcome = orchestrator.start(question, tickets, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    _assert_verified(outcome.receipt, tickets, "support_hours", 8.5)


def test_unrelated_question_escalates(tickets, orchestrator):
    outcome = orchestrator.start("What was customer satisfaction in Q3?", tickets, pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None


def test_grouped_declared_metric_runs_every_segment(tickets, orchestrator):
    outcomes = orchestrator.start_all(
        "How many open tickets by segment in Q3?", tickets, pace_ms=0
    )
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    by_segment = {o.receipt.filters["segment"]: o.answer.value for o in outcomes}
    assert by_segment == {"enterprise": 4.0, "midmarket": 3.0, "smb": 2.0}
    for outcome in outcomes:
        _assert_verified(outcome.receipt, tickets, "open_tickets", outcome.answer.value)


def test_ranking_declared_metric(tickets, orchestrator):
    outcomes = orchestrator.start_all(
        "Which segment had the highest open tickets in Q3?", tickets, pace_ms=0
    )
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    events = orchestrator.events.read(outcomes[0].run_id)
    ranking = next(e.payload for e in events if e.type == "ranking.computed")
    assert ranking["ranking"][0]["label"] == "enterprise"
    assert ranking["ranking"][0]["value"] == 4.0


def test_cli_verify_loads_declared_contracts(tmp_path):
    """A receipt for a declared metric re-verifies in a process that loads contracts."""
    db = str(tmp_path / "verify-runs.db")
    env = {
        **__import__("os").environ,
        "CROSSCHECK_DB": db,
        "CROSSCHECK_DATA_DIR": str(tmp_path / "var"),
        "CROSSCHECK_METRIC_CONTRACTS": CONTRACTS,
    }
    run = subprocess.run(
        [sys.executable, "-m", "crosscheck.cli", "run",
         "How many open tickets in Q3 for enterprise customers?",
         "--dataset", DATASET, "--json"],
        capture_output=True, text=True, check=True, env=env,
    )
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(run.stdout)
    verify = subprocess.run(
        [sys.executable, "-m", "crosscheck.cli", "verify", str(receipt_path),
         "--dataset", DATASET, "--db", db, "--json"],
        capture_output=True, text=True, check=False, env=env,
    )
    assert verify.returncode == 0, verify.stdout + verify.stderr
    body = __import__("json").loads(verify.stdout)
    assert body["ok"] is True and body["checks"]
    assert all(c["ok"] for c in body["checks"])


def test_empty_period_escalates_for_a_declared_metric(tickets, orchestrator):
    outcome = orchestrator.start("How many open tickets in Q4 2025?", tickets, pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None
