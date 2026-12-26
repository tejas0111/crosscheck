"""Scaling a challenge dataset can leave a legitimate zero unchanged."""

import os

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import Dataset, demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.sql import SQLError, SQLSandbox


@pytest.fixture(params=["sqlite", "duckdb", "postgres"])
def backend(request, tmp_path):
    if request.param == "sqlite":
        dataset = Dataset(name="mini", tables={"orders": [{"order_id": "O-1"}]})
        sandbox = SQLSandbox(dataset)
    elif request.param == "duckdb":
        duckdb = pytest.importorskip("duckdb")
        from crosscheck.duckdb_backend import DuckDBBackend

        path = tmp_path / "warehouse.duckdb"
        with duckdb.connect(str(path)) as conn:
            conn.execute("CREATE TABLE orders AS SELECT 'O-1' AS order_id")
        sandbox = DuckDBBackend(path)
    else:
        from crosscheck.postgres_backend import PostgresBackend

        dsn = os.environ.get("CROSSCHECK_TEST_PG_DSN", "postgresql:///crosscheck_test")
        try:
            sandbox = PostgresBackend(dsn, time_limit_s=30)
        except SQLError:
            pytest.skip("PostgreSQL test database unavailable")
    with sandbox:
        yield sandbox


def test_zero_count_passes_precheck_and_requires_independent_agreement(backend):
    sql = "SELECT COUNT(*) FROM orders WHERE order_id IS NULL"
    assert backend.derives_value(sql, 0.0, expected_fn=lambda ds: 0.0)
    assert backend.derives_value(sql, 0.0)
    assert not backend.derives_value(sql, 0.0, expected_fn=lambda ds: 5.0)
    expected = iter([0.0, 5.0])
    assert not backend.derives_value(sql, 0.0, expected_fn=lambda ds: next(expected))


def test_unchanged_nonzero_constant_is_rejected_even_with_agreement(backend):
    sql = "SELECT 5.0 FROM orders LIMIT 1"
    assert not backend.derives_value(sql, 5.0, expected_fn=lambda ds: 5.0)


def _run(tmp_path, question):
    settings = Settings(db_path=str(tmp_path / "r.db"), data_dir=str(tmp_path / "var"))
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    dataset = demo_dataset()
    outcomes = Orchestrator(settings, events, runs).start_all(question, dataset, pace_ms=0)
    for outcome in outcomes:
        assert outcome.status is RunStatus.COMPLETED
        assert outcome.answer is not None
        checks = verify_receipt(outcome.receipt, dataset)
        assert checks and all(check.ok for check in checks)
    return outcomes, events


def test_enterprise_refund_rate_series_includes_verified_zero(tmp_path):
    outcomes, events = _run(
        tmp_path, "What was the monthly trend of refund rate in 2026 for enterprise customers?"
    )
    assert len(outcomes) == 12
    [series] = [e.payload for e in events.read(outcomes[0].run_id) if e.type == "series.computed"]
    assert series["unit"] == "%"
    assert len(series["points"]) == 12
    february = series["points"][1]
    assert february["month"] == "2026-02"
    assert february["value"] == outcomes[1].answer.value == 0.0
    assert february["receipt_hash"] == outcomes[1].receipt.receipt_hash


def test_february_enterprise_refund_rate_is_verified_zero(tmp_path):
    [outcome], _ = _run(
        tmp_path, "What was the refund rate in February 2026 for enterprise customers?"
    )
    assert outcome.answer.value == 0.0


@pytest.mark.parametrize(
    "question",
    [
        "What was order count in Q4 2025?",
        "What was refund rate in Q4 2025?",
    ],
)
def test_empty_period_escalates_instead_of_certifying_zero(question, tmp_path):
    settings = Settings(db_path=str(tmp_path / "r.db"), data_dir=str(tmp_path / "var"))
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    outcomes = Orchestrator(settings, events, runs).start_all(
        question, demo_dataset(), pace_ms=0
    )
    assert all(outcome.status is RunStatus.ESCALATED for outcome in outcomes)
    assert all(outcome.answer is None and outcome.receipt is None for outcome in outcomes)


def test_ranking_over_empty_relative_period_publishes_no_zero_ranking(tmp_path):
    settings = Settings(db_path=str(tmp_path / "r.db"), data_dir=str(tmp_path / "var"))
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    outcomes = Orchestrator(settings, events, runs).start_all(
        "Which customer segment had the highest refund rate last year?",
        demo_dataset(),
        pace_ms=0,
    )
    assert all(outcome.status is RunStatus.ESCALATED for outcome in outcomes)
    assert all(outcome.answer is None and outcome.receipt is None for outcome in outcomes)
    for outcome in outcomes:
        assert not [
            event for event in events.read(outcome.run_id) if event.type == "ranking.computed"
        ]
