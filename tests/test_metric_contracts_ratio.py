"""Composed row walks must agree with SQL on both real and challenge data."""

import json

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import Dataset
from crosscheck.events import EventStore
from crosscheck.metric_contracts import ContractError, load_contracts
from crosscheck.metrics import unregister_metric
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric

COUNT = {"op": "count", "table": "tickets"}
HOURS = {"op": "sum", "table": "tickets", "field": "hours"}
WORK = {"op": "sum", "table": "logs", "field": "spent", "join_key": "ticket_id"}
GAP = {"op": "difference", "left": HOURS, "right": WORK}
RATE = {"op": "ratio", "numerator": WORK, "denominator": COUNT}


@pytest.fixture
def contract(tmp_path):
    def load(spec, expression="COUNT(*)"):
        metric = {
            "name": "support_score",
            "requires": ["tickets", "logs"],
            "filter_table": "tickets",
            "first_pass_sql": (
                "WITH selected AS (SELECT * FROM tickets WHERE {filters}), "
                "work AS (SELECT SUM(spent) AS total FROM logs JOIN selected USING(ticket_id)) "
                f"SELECT {expression} AS value FROM selected"
            ),
            "independent": spec,
        }
        path = tmp_path / "metrics.json"
        path.write_text(json.dumps({"metrics": [metric]}))
        load_contracts(path)

    yield load
    unregister_metric("support_score")


@pytest.fixture
def dataset():
    base = dict(segment="enterprise", created_at="2026-07-01", region="NA", status="open")
    return Dataset(
        name="support",
        tables={
            "tickets": [
                dict(base, ticket_id="T1", hours=8.0),
                dict(base, ticket_id="T2", hours=4.0, created_at="2026-09-30"),
                dict(base, ticket_id="T3", hours=50.0, segment="smb"),
                dict(base, ticket_id="T4", hours=60.0, created_at="2026-10-01"),
            ],
            "logs": [
                {"ticket_id": "T1", "spent": 2.0},
                {"ticket_id": "T1", "spent": 3.0},
                {"ticket_id": "T3", "spent": 40.0},
                {"ticket_id": "T4", "spent": 20.0},
            ],
        },
    )


@pytest.mark.parametrize(
    "spec,expression,expected",
    [
        (RATE, "(SELECT total FROM work) / COUNT(*)", 2.5),
        (GAP, "SUM(hours) - (SELECT total FROM work)", 7.0),
        ({**RATE, "numerator": GAP}, "(SUM(hours) - (SELECT total FROM work)) / COUNT(*)", 3.5),
    ],
)
def test_composed_metric_verifies_end_to_end(contract, dataset, spec, expression, expected):
    contract(spec, expression)
    runs = RunStore()
    outcome = Orchestrator(Settings(), EventStore(), runs).start(
        "What was support score in Q3 for enterprise customers?", dataset, pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None and outcome.answer.value == expected
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    checks = verify_receipt(receipt, dataset)
    assert checks and all(c.ok for c in checks), [c.line() for c in checks if not c.ok]


@pytest.mark.parametrize("filters", [{"status": "closed"}, {"region": "EMEA"}, {"start": "2027"}])
def test_empty_filtered_denominator_raises(contract, dataset, filters):
    contract(RATE)
    with pytest.raises(ValueError, match="^no data for support_score$"):
        recompute_metric(dataset, "support_score", **filters)


@pytest.mark.parametrize(
    "spec,message",
    [
        ({"op": "ratio", "numerator": COUNT}, "denominator"),
        ({**GAP, "left": []}, "left"),
        ({**GAP, "right": {**COUNT, "op": "median"}}, "right.*median"),
        ({**RATE, "numerator": {"op": []}}, "numerator.*op"),
        ({**RATE, "denominator": {**COUNT, "table": "missing"}}, "denominator.*table"),
        ({**RATE, "denominator": {**COUNT, "field": "hours"}}, "denominator.*field"),
        ({**GAP, "left": {**HOURS, "field": None}}, "left.*field"),
        ({**GAP, "right": {**WORK, "join_key": None}}, "right.*join_key"),
        ({**RATE, "table": "tickets"}, "table"),
        ({**RATE, "numerator": {**GAP, "left": RATE}}, "depth"),
    ],
)
def test_invalid_composition_rejected_at_load(contract, spec, message):
    with pytest.raises(ContractError, match=message):
        contract(spec)
