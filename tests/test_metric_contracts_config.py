"""A metric catalog can be supplied as data, not Python code.

A team with its own tables declares both methods in a JSON contract; the protocol,
intent parser, analyst, verifier and receipt verifier work without a package edit.
"""

from __future__ import annotations

import json

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import Dataset
from crosscheck.events import EventStore
from crosscheck.intent import parse_intent
from crosscheck.metrics import pack_for, unregister_metric
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore


def _contract(**overrides):
    base = {
        "name": "open_tickets",
        "label": "Open tickets",
        "unit": "tickets",
        "requires": ["tickets"],
        "filter_table": "tickets",
        "first_pass_sql": "SELECT COUNT(*) AS value FROM tickets WHERE {filters}",
        "independent": {"table": "tickets", "op": "count"},
        "keywords": ["open tickets", "ticket count"],
        "statuses": ["open", "closed"],
    }
    base.update(overrides)
    return {"metrics": [base]}


def _tickets_dataset() -> Dataset:
    return Dataset(
        name="support",
        tables={
            "tickets": [
                {
                    "ticket_id": "T-1",
                    "segment": "enterprise",
                    "created_at": "2026-07-05",
                    "status": "open",
                    "region": "NA",
                    "hours": 3.0,
                },
                {
                    "ticket_id": "T-2",
                    "segment": "enterprise",
                    "created_at": "2026-08-05",
                    "status": "open",
                    "region": "NA",
                    "hours": 5.0,
                },
                {
                    "ticket_id": "T-3",
                    "segment": "smb",
                    "created_at": "2026-07-05",
                    "status": "closed",
                    "region": "EMEA",
                    "hours": 2.0,
                },
            ]
        },
    )


def _write(path, contract):
    path.write_text(json.dumps(contract))
    return path


def test_a_declared_metric_on_a_new_schema_runs_end_to_end(tmp_path):
    from crosscheck.metric_contracts import load_contracts

    path = _write(tmp_path / "tickets.json", _contract())
    try:
        names = load_contracts(path)
        assert names == ["open_tickets"]
        dataset = _tickets_dataset()
        pack = pack_for(dataset.table_names)
        assert pack.metrics == ("open_tickets",)
        intent = parse_intent(
            "How many open tickets in Q3 for enterprise customers?", pack.metrics
        )
        assert intent.metric == "open_tickets"
        assert intent.filters() == {
            "segment": "enterprise",
            "start": "2026-07-01",
            "end": "2026-09-30",
            "status": "open",
        }
        events, runs = EventStore(), RunStore()
        outcome = Orchestrator(Settings(), events, runs).start(
            "How many open tickets in Q3 for enterprise customers?",
            dataset,
            pace_ms=0,
        )
        assert outcome.status is RunStatus.COMPLETED
        assert outcome.answer is not None
        assert outcome.answer.value == 2.0
        receipt = runs.get_receipt(outcome.run_id)
        assert receipt is not None
        checks = verify_receipt(receipt, dataset)
        assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    finally:
        unregister_metric("open_tickets")


def test_a_two_table_contract_verifies_joined_rows_end_to_end(tmp_path):
    """A declared metric may aggregate a child table filtered through its parent."""
    from crosscheck.metric_contracts import load_contracts

    contract = {
        "metrics": [
            {
                "name": "items_sold",
                "label": "Items sold",
                "unit": "items",
                "requires": ["orders", "order_items"],
                "filter_table": "orders",
                "first_pass_sql": "SELECT COUNT(*) AS value FROM order_items",
                "verified_sql": (
                    "SELECT COUNT(*) AS value FROM order_items oi "
                    "JOIN orders ON orders.order_id = oi.order_id WHERE {filters}"
                ),
                "independent": {
                    "table": "order_items",
                    "join_key": "order_id",
                    "op": "count",
                },
                "keywords": ["items sold"],
            }
        ]
    }
    path = _write(tmp_path / "items.json", contract)
    dataset = Dataset(
        name="items",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "enterprise", "created_at": "2026-07-05"},
                {"order_id": "O-2", "segment": "smb", "created_at": "2026-08-05"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 2, "unit_price": 10.0},
                {"order_id": "O-1", "qty": 1, "unit_price": 20.0},
                {"order_id": "O-2", "qty": 3, "unit_price": 30.0},
            ],
        },
    )
    try:
        load_contracts(path)
        events, runs = EventStore(), RunStore()
        outcome = Orchestrator(Settings(), events, runs).start(
            "How many items sold in Q3 for enterprise customers?",
            dataset,
            pace_ms=0,
        )
        assert outcome.status is RunStatus.COMPLETED
        assert outcome.answer is not None and outcome.answer.value == 2.0
        receipt = runs.get_receipt(outcome.run_id)
        assert receipt is not None
        checks = verify_receipt(receipt, dataset)
        assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    finally:
        unregister_metric("items_sold")


def test_adjudicator_grounds_a_declared_metric_from_its_independent_method(tmp_path):
    """Declared metrics also get an adjudicator-owned reference, not payload trust."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.budget import Budget
    from crosscheck.metric_contracts import load_contracts
    from crosscheck.models import Challenge, Proposal, SubQuestion
    from crosscheck.tools.registry import Toolbox
    from crosscheck.tools.sql import SQLSandbox

    contract = _contract()
    path = _write(tmp_path / "tickets.json", contract)
    try:
        load_contracts(path)
        dataset = _tickets_dataset()
        with SQLSandbox(dataset) as sandbox:
            toolbox = Toolbox(dataset, sandbox, Budget())
            adjudicator = Adjudicator(gateway=None, budget=Budget(), toolbox=toolbox)
            sub = SubQuestion(
                id="q1",
                question="How many open tickets?",
                metric="open_tickets",
                filters={},
            )
            naive, row = adjudicator._own_numbers(sub)
            assert naive is None
            assert row == 3.0  # independent row walk over the tickets table
            proposal = Proposal(claim="wrong", value=999.0, sql="SELECT 999", reasoning="bad")
            challenge = Challenge(
                agrees=False, value=3.0, detail={"value": 3.0}, reasoning="row walk"
            )
            ruling = adjudicator._rule(proposal, challenge, sub)
            assert ruling.actionable is True
            assert ruling.culprit == "analyst"
            assert "declared metric" in ruling.critique and "3.00" in ruling.critique
    finally:
        unregister_metric("open_tickets")


def test_a_declared_sum_with_filters_matches_both_methods(tmp_path):
    from crosscheck.metric_contracts import load_contracts

    contract = _contract(
        name="support_hours",
        label="Support hours",
        unit="hours",
        first_pass_sql="SELECT ROUND(SUM(hours), 2) AS value FROM tickets WHERE {filters}",
        independent={"table": "tickets", "op": "sum", "field": "hours"},
        keywords=["support hours", "hours logged"],
    )
    path = _write(tmp_path / "hours.json", contract)
    try:
        load_contracts(path)
        dataset = _tickets_dataset()
        events, runs = EventStore(), RunStore()
        outcome = Orchestrator(Settings(), events, runs).start(
            "What was support hours in Q3 for enterprise customers?",
            dataset,
            pace_ms=0,
        )
        assert outcome.status is RunStatus.COMPLETED
        assert outcome.answer is not None
        assert outcome.answer.value == 8.0
        assert all(c.ok for c in verify_receipt(runs.get_receipt(outcome.run_id), dataset))
    finally:
        unregister_metric("support_hours")


@pytest.mark.parametrize(
    "bad,message",
    [
        ({"independent": {"table": "tickets", "op": "median"}}, "op"),
        ({"independent": {"table": "tickets", "op": "sum"}}, "field"),
        ({"first_pass_sql": "DELETE FROM tickets"}, "forbidden"),
        ({"name": "revenue"}, "already exists"),
        ({"requires": ["tickets"], "filter_table": "nope"}, "filter_table"),
    ],
)
def test_invalid_contracts_are_rejected(tmp_path, bad, message):
    from crosscheck.metric_contracts import ContractError, load_contracts

    path = _write(tmp_path / "bad.json", _contract(**bad))
    with pytest.raises(ContractError, match=message):
        load_contracts(path)


def test_contracts_load_from_settings_on_orchestrator_start(tmp_path):
    path = _write(tmp_path / "tickets.json", _contract())
    try:
        settings = Settings(metric_contracts=str(path))
        events, runs = EventStore(), RunStore()
        outcome = Orchestrator(settings, events, runs).start(
            "How many open tickets?", _tickets_dataset(), pace_ms=0
        )
        assert outcome.status is RunStatus.COMPLETED
        assert outcome.answer.value == 2.0
    finally:
        unregister_metric("open_tickets")
