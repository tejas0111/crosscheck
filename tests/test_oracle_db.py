"""A separate PostgreSQL database can act as a source-independent oracle."""

from __future__ import annotations

import os

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.oracle_db import OracleDB
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore

F = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
DSN = os.environ.get("CROSSCHECK_TEST_ORACLE_PG_DSN", "postgresql:///crosscheck_oracle")
QUESTION = "What was net revenue in Q3 for enterprise customers?"


def test_oracle_db_reads_canonical_value_and_seals_identity():
    try:
        with OracleDB(DSN) as oracle:
            value = oracle.value("revenue", F)
    except Exception:  # noqa: BLE001 - skip cleanly when Postgres is absent
        pytest.skip("PostgreSQL oracle database unavailable")
    assert value == pytest.approx(97653.58, abs=0.01)
    assert len(oracle.sha256) == 64


def test_postgres_oracle_binds_acceptance_and_receipt():
    settings = Settings(oracle_pg_dsn=DSN, require_oracle=True)
    events, runs = EventStore(), RunStore()
    try:
        outcome = Orchestrator(settings, events, runs).start(QUESTION, demo_dataset(), pace_ms=0)
    except Exception:  # noqa: BLE001 - skip cleanly when Postgres is absent
        pytest.skip("PostgreSQL oracle database unavailable")
    assert outcome.status is RunStatus.COMPLETED
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    assert receipt.assurance == "independent-source"
    with OracleDB(DSN) as oracle:
        assert receipt.oracle_sha256 == oracle.sha256
        checks = verify_receipt(receipt, demo_dataset(), oracle_db=oracle)
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]


def test_disagreeing_postgres_oracle_prevents_a_receipt():
    bad = os.environ.get("CROSSCHECK_TEST_ORACLE_BAD_DSN", "postgresql:///crosscheck_oracle_bad")
    settings = Settings(oracle_pg_dsn=bad)
    events, runs = EventStore(), RunStore()
    try:
        outcome = Orchestrator(settings, events, runs).start(QUESTION, demo_dataset(), pace_ms=0)
    except Exception:  # noqa: BLE001 - skip cleanly when Postgres is absent
        pytest.skip("PostgreSQL oracle database unavailable")
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None
    assert runs.get_receipt(outcome.run_id) is None
