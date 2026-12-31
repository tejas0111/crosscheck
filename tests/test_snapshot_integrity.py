import pytest

from crosscheck.config import Settings
from crosscheck.dataset import Dataset, demo_dataset, demo_saas_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus, SubQuestion
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.warehouse import validate_dataset

MARCH = "What was net revenue for March 2026 for enterprise customers?"


@pytest.fixture
def engine(tmp_path):
    return Orchestrator(Settings(data_dir=str(tmp_path), pace_ms=0), EventStore(), RunStore())


def assert_refused(engine, dataset, *details):
    result = engine.start(MARCH, dataset)
    assert result.status is RunStatus.ESCALATED
    assert result.answer is result.receipt is engine.runs.get_receipt(result.run_id) is None
    events = engine.events.read(result.run_id)
    assert not any(e.type.startswith(("proposal.", "tool.", "challenge.")) for e in events)
    assert events[-1].type == "run.escalated"
    assert events[-1].payload["attempts"] == 0
    reason = events[-1].payload["reason"]
    for detail in ("integrity", *details):
        assert detail in reason
    assert engine.events.verify_chain(result.run_id)


def test_duplicate_refund(engine):
    dataset = demo_dataset()
    refunds = dataset.tables["refunds"]
    refunds.append(next(r.copy() for r in refunds if r["refund_id"] == "R-0069"))
    assert_refused(engine, dataset, "duplicate", "refunds.refund_id", "R-0069", "2 rows")


def test_missing_key_in_first_row_refuses_before_csv_archival(engine):
    dataset = demo_dataset()
    del dataset.table("refunds")[0]["refund_id"]
    assert_refused(engine, dataset, "missing", "refunds.refund_id")


def test_preplanned_part_still_checks_snapshot(engine):
    dataset = demo_dataset()
    dataset.table("refunds")[0]["order_id"] = "unknown"
    part = SubQuestion(id="p2", question=MARCH, metric="revenue")
    result = engine.start_part(part, dataset)
    assert result.status is RunStatus.ESCALATED
    assert result.receipt is None
    assert "unknown" in engine.events.read(result.run_id)[-1].payload["reason"]


def test_orphan_ticket_event(engine):
    dataset = Dataset(
        "support",
        {
            "tickets": [{"ticket_id": "T-1"}],
            "ticket_events": [{"event_id": "E-1", "ticket_id": "T-2"}],
        },
    )
    assert_refused(engine, dataset, "ticket_events.ticket_id", "tickets.ticket_id", "T-2")


def test_integrity_whitespace_stripping(engine):
    """Whitespace in key values should be stripped so padded/pre-spaced IDs match."""
    from crosscheck.integrity import _key
    # Whitespace around values should be stripped; leading zeroes preserved.
    assert _key(" O-1001") == "O-1001"
    assert _key("O-1001") == "O-1001"
    assert _key("  O-0100 ") == "O-0100"
    assert _key(None) == ""
    assert _key("") == ""
    assert _key("   ") == ""


def test_legacy_resume_rechecks_even_when_hash_matches(engine, monkeypatch):
    dataset = demo_dataset()
    dataset.table("refunds").append(dataset.table("refunds")[0].copy())
    engine.runs.create_run("legacy", MARCH, dataset.name, engine.config_for(dataset))
    engine.events.append("legacy", "run.created", "system", {"dataset_sha256": dataset.sha256()})
    monkeypatch.setattr(engine, "_dataset_for_run", lambda run: dataset)
    assert engine.resume("legacy").status is RunStatus.ESCALATED
    assert engine.runs.get_receipt("legacy") is None
    assert "refunds.refund_id" in engine.events.read("legacy")[-1].payload["reason"]


def test_many_children_without_optional_ids(engine):
    dataset = demo_dataset()
    for table, column in (("refunds", "refund_id"), ("order_items", "item_id")):
        for row in dataset.table(table):
            del row[column]
    validate_dataset(dataset)
    assert engine.start(MARCH, dataset).answer.value == 27983.67


def test_missing_order_reports_both_child_tables(engine):
    dataset = demo_dataset()
    dataset.tables["orders"] = [r for r in dataset.table("orders") if r["order_id"] != "O-1257"]
    assert_refused(
        engine,
        dataset,
        "orphan",
        "order_items.order_id",
        "refunds.order_id",
        "orders.order_id",
        "O-1257",
        "4 rows",
    )


@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("orders", "order_id"),
        ("order_items", "item_id"),
        ("accounts", "account_id"),
        ("subscriptions", "subscription_id"),
        ("users", "user_id"),
        ("tickets", "ticket_id"),
    ],
)
def test_other_duplicate_keys(engine, table, column):
    dataset = demo_dataset()
    if table == "tickets":
        dataset = Dataset("custom", {table: [{column: "T-1"}]})
    elif table not in dataset.tables:
        dataset = demo_saas_dataset()
    rows = dataset.table(table)
    rows.append(rows[0].copy())
    assert_refused(engine, dataset, "duplicate", f"{table}.{column}", rows[0][column])


def test_optional_parent_and_saas_links(engine):
    dataset = demo_dataset()
    dataset.tables["customers"] = [{"customer_id": "other"}]
    assert_refused(engine, dataset, "orders.customer_id", "customers.customer_id")
    dataset = demo_saas_dataset()
    for table in ("subscriptions", "users"):
        dataset.table(table)[0]["account_id"] = "missing-account"
    assert_refused(
        engine, dataset, "subscriptions.account_id", "users.account_id", "missing-account"
    )


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        (MARCH, 27983.67),
        ("What was net revenue in Q3 for enterprise customers?", 97653.58),
        ("What was average order value in Q3 for enterprise customers?", 1775.52),
    ],
)
def test_clean_replay_and_corrupt_replay(engine, question, expected):
    dataset = demo_dataset()
    result = engine.start(question, dataset)
    assert result.answer.value == expected
    assert all(c.ok for c in verify_receipt(result.receipt, dataset, events=engine.events))
    created = engine.events.read(result.run_id)[0]
    assert "refunds.refund_id" in created.payload["integrity_checks"]
    dataset.table("refunds").append(dataset.table("refunds")[0].copy())
    rebound = result.receipt.model_copy(update={"dataset_sha256": dataset.sha256()}).sealed()
    checks = verify_receipt(rebound, dataset)
    assert any(not c.ok and "duplicate" in c.detail for c in checks)
