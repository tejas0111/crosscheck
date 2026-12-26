import json
from pathlib import Path

import pytest

from crosscheck import metrics
from crosscheck.config import Settings
from crosscheck.dataset import load_dataset
from crosscheck.events import EventStore
from crosscheck.metric_contracts import load_contracts
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore

CONTRACTS = "config/metrics.example.json"


def test_shared_requirements_and_unregister():
    original = metrics.PACKS
    names = load_contracts(CONTRACTS)
    try:
        assert names == ["open_tickets", "support_hours"]
        pack = metrics.pack_for(["tickets"])
        assert pack.metrics == ("open_tickets", "support_hours")
        assert pack.default_metric == "open_tickets"
        assert [p for p in metrics.PACKS if p.requires == {"tickets"}] == [pack]
        metrics.unregister_metric("open_tickets")
        remaining = metrics.pack_for(["tickets"])
        assert remaining.name == "declared_support_hours"
        assert remaining.metrics == ("support_hours",)
        assert remaining.default_metric == "support_hours"
    finally:
        for name in names:
            metrics.unregister_metric(name)
    assert original == metrics.PACKS


@pytest.mark.parametrize("named", [False, True])
def test_single_or_explicit_pack(tmp_path, named):
    definitions = json.loads(Path(CONTRACTS).read_text())["metrics"]
    if named:
        for definition in definitions:
            definition["pack_name"] = "support"
    else:
        definitions = definitions[:1]
    path = tmp_path / "contracts.json"
    path.write_text(json.dumps({"metrics": definitions}))
    names = load_contracts(path)
    try:
        pack = metrics.pack_for(["tickets"])
        assert pack.name == ("support" if named else "declared_open_tickets")
        assert pack.metrics == tuple(d["name"] for d in definitions)
        assert pack.default_metric == "open_tickets"
    finally:
        for name in names:
            metrics.unregister_metric(name)


@pytest.fixture
def tickets(tmp_path):
    names = load_contracts(CONTRACTS)
    try:
        dataset = load_dataset(Path("data/tickets-demo"))
        settings = Settings(data_dir=str(tmp_path), metric_contracts="").ensure_duckdb(dataset)
        events = EventStore()
        yield dataset, Orchestrator(settings, events, RunStore()), events
    finally:
        for name in names:
            metrics.unregister_metric(name)


def test_grouped_tickets(tickets):
    dataset, orchestrator, _ = tickets
    question = "How many open tickets by segment in Q3?"
    outcomes = orchestrator.start_all(question, dataset, pace_ms=0)
    assert len(outcomes) == 3
    counts = {}
    for outcome in outcomes:
        assert outcome.status is RunStatus.COMPLETED
        receipt = outcome.receipt
        assert receipt.metric == "open_tickets"
        assert all(check.ok for check in verify_receipt(receipt, dataset))
        counts[receipt.filters["segment"]] = receipt.answer.value
    assert counts == {"enterprise": 4, "midmarket": 3, "smb": 2}


def test_ranked_tickets(tickets):
    dataset, orchestrator, events = tickets
    question = "Which segment had the highest open tickets in Q3?"
    outcomes = orchestrator.start_all(question, dataset, pace_ms=0)
    assert len(outcomes) == 3
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    ranking = next(
        e.payload["ranking"] for e in events.read(outcomes[0].run_id)
        if e.type == "ranking.computed"
    )
    assert [(row["label"], row["value"]) for row in ranking] == [
        ("enterprise", 4), ("midmarket", 3), ("smb", 2)
    ]
