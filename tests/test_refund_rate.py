from crosscheck.agents.analyst import rigorous_sql
from crosscheck.config import Settings
from crosscheck.dataset import Dataset, demo_dataset
from crosscheck.duckdb_backend import DuckDBBackend
from crosscheck.duckdb_export import write_duckdb
from crosscheck.duckdb_recompute import duckdb_recompute_value
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric
from crosscheck.tools.sql import SQLSandbox

Q3 = {"start": "2026-07-01", "end": "2026-09-30"}
FILTERS = {**Q3, "segment": "enterprise"}


def test_refund_rate_counts_each_item_and_refund_once():
    data = demo_dataset()
    orders = {
        o["order_id"]
        for o in data.table("orders")
        if o["segment"] == "enterprise" and Q3["start"] <= o["created_at"] <= Q3["end"]
    }
    items = [i for i in data.table("order_items") if i["order_id"] in orders]
    counted = {i["order_id"] for i in items}
    gross = sum(i["qty"] * i["unit_price"] for i in items)
    refunds = sum(r["amount"] for r in data.table("refunds") if r["order_id"] in counted)
    result = recompute_metric(data, "refund_rate", **FILTERS)
    assert result["value"] == round(refunds / gross * 100, 2)
    assert result["naive_join_value"] != result["value"]


def test_itemless_refunds_are_excluded_and_zero_gross_returns_zero(tmp_path):
    data = Dataset(
        "edge",
        {
            "orders": [
                {"order_id": 1, "region": "NA"},
                {"order_id": 2, "region": "NA"},
                {"order_id": 3, "region": "EMEA"},
            ],
            "order_items": [
                {"order_id": 1, "qty": 2, "unit_price": 40},
                {"order_id": 3, "qty": 1, "unit_price": 0},
            ],
            "refunds": [
                {"order_id": 1, "amount": 10},
                {"order_id": 2, "amount": 80},
                {"order_id": 3, "amount": 5},
            ],
        },
    )
    path = write_duckdb(data, tmp_path / "edge.duckdb")
    with SQLSandbox(data) as sql, DuckDBBackend(path) as backend:
        for region, expected in [("NA", 12.5), ("EMEA", 0.0)]:
            filters = {"region": region}
            assert recompute_metric(data, "refund_rate", **filters)["value"] == expected
            assert sql.execute(rigorous_sql("refund_rate", filters)).scalar() == expected
            assert duckdb_recompute_value(backend._conn, "refund_rate", filters) == expected


def test_refund_rate_corrects_fanout_and_reverifies():
    data = demo_dataset()
    events = EventStore()
    outcome = Orchestrator(Settings(), events, RunStore()).start(
        "What was the refund rate in Q3 for enterprise customers?", data, pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    log = events.read(outcome.run_id)
    assert [e.payload["kind"] for e in log if e.type == "verdict.rendered"] == [
        "DISPUTED",
        "ACCEPTED",
    ]
    expected = recompute_metric(data, "refund_rate", **FILTERS)
    assert (
        next(e.payload["value"] for e in log if e.type == "claim.proposed")
        == expected["naive_join_value"]
    )
    assert outcome.answer.value == expected["value"]
    assert outcome.receipt.filters == FILTERS
    assert all(c.ok for c in verify_receipt(outcome.receipt, data))


def test_refund_rate_last_quarter_binds_dataset_dates():
    data = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        "What was the refund rate last quarter for enterprise customers?", data, pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.receipt.filters == FILTERS
    assert outcome.answer.value == recompute_metric(data, "refund_rate", **FILTERS)["value"]


def test_duckdb_refund_rate_matches_python(tmp_path):
    data = demo_dataset()
    with DuckDBBackend(write_duckdb(data, tmp_path / "orders.duckdb")) as backend:
        for filters in [
            FILTERS,
            {**FILTERS, "region": "NA", "status": "completed"},
            {"start": "2099-01-01"},
        ]:
            assert (
                duckdb_recompute_value(backend._conn, "refund_rate", filters)
                == (recompute_metric(data, "refund_rate", **filters)["value"])
            )


def test_refund_rate_ranks_segments():
    data = demo_dataset()
    events = EventStore()
    outcomes = Orchestrator(Settings(), events, RunStore()).start_all(
        "Which segment had the highest refund rate in Q3?", data, pace_ms=0
    )
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    ranking = next(
        e.payload["ranking"]
        for e in events.read(outcomes[0].run_id)
        if e.type == "ranking.computed"
    )
    expected = [
        recompute_metric(data, "refund_rate", segment=s, **Q3)["value"]
        for s in ("enterprise", "midmarket", "smb")
    ]
    assert [r["value"] for r in ranking] == sorted(expected, reverse=True)
