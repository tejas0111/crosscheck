"""Real PostgreSQL pushdown backend integration tests.

Skipped automatically when no local PostgreSQL test database is available.
Set CROSSCHECK_TEST_PG_DSN to point at a database prepared with
`scripts/postgres_load.py --dsn <dsn>`.
"""

from __future__ import annotations

import os

import pytest

from crosscheck.agents.analyst import naive_revenue_sql, rigorous_revenue_sql
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric
from crosscheck.tools.sql import SQLError

DSN = os.environ.get("CROSSCHECK_TEST_PG_DSN", "postgresql:///crosscheck_oracle")
F = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
QUESTION = "What was net revenue in Q3 for enterprise customers?"


@pytest.fixture(scope="module")
def pg_backend():
    try:
        import psycopg  # noqa: F401

        from crosscheck.postgres_backend import PostgresBackend

        backend = PostgresBackend(DSN, time_limit_s=30)
    except (ImportError, SQLError):
        pytest.skip("PostgreSQL test database unavailable")
    yield backend
    backend.close()


def test_postgres_pushdown_matches_canonical_recompute(pg_backend):
    snapshot = pg_backend.snapshot()
    expected = recompute_metric(snapshot, metric="revenue", **F)["value"]
    assert float(pg_backend.execute(rigorous_revenue_sql(F)).scalar()) == pytest.approx(
        expected, abs=0.01
    )
    assert float(pg_backend.execute(naive_revenue_sql(F)).scalar()) > expected
    assert pg_backend.recompute_value("revenue", F) == pytest.approx(expected, abs=0.01)


def test_postgres_challenge_copies_bind_sql_to_independent_recompute(pg_backend):
    expected = recompute_metric(pg_backend.snapshot(), metric="revenue", **F)["value"]
    assert pg_backend.derives_value(
        rigorous_revenue_sql(F), expected, recompute_spec=("revenue", F)
    ) is True
    assert pg_backend.derives_value(
        "SELECT 97653.58 AS net_revenue FROM orders LIMIT 1",
        expected,
        recompute_spec=("revenue", F),
    ) is False
    assert pg_backend.challenge_tables() == []


def test_postgres_rejects_non_select_and_unrelated_queries(pg_backend):
    with pytest.raises(SQLError):
        pg_backend.execute("DELETE FROM orders")
    with pytest.raises(SQLError):
        pg_backend.execute("SELECT 1")


def test_full_disputed_run_and_receipt_over_postgres(tmp_path):
    settings = Settings(postgres_dsn=DSN, data_dir=str(tmp_path / "var"))
    events, runs = EventStore(), RunStore()
    try:
        outcome = Orchestrator(settings, events, runs).start(
            QUESTION, settings.load_postgres_snapshot(), pace_ms=0
        )
    except SQLError:
        pytest.skip("PostgreSQL test database unavailable")
    assert outcome.status is RunStatus.COMPLETED
    expected = recompute_metric(settings.load_postgres_snapshot(), metric="revenue", **F)["value"]
    assert outcome.answer is not None and outcome.answer.value == pytest.approx(expected, abs=0.01)
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    sandbox = settings.postgres_backend()
    try:
        checks = verify_receipt(receipt, settings.load_postgres_snapshot(), sql_sandbox=sandbox)
    finally:
        sandbox.close()
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
