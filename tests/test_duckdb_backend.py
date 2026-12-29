"""Read-only DuckDB pushdown: SQL and challenge copies run in the database.

The in-memory path loads every table into Python and copies it into SQLite. This
backend keeps the dataset in DuckDB, pushes the analyst's SQL down, and builds
randomized challenge copies as DuckDB temp tables - no full Python copy for the
SQL side.
"""

from __future__ import annotations

import pytest

from crosscheck.agents.analyst import rigorous_revenue_sql
from crosscheck.dataset import Dataset, demo_dataset
from crosscheck.tools.recompute import recompute_metric
from crosscheck.tools.sql import SQLError


def _duckdb_file(tmp_path, dataset: Dataset):
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "warehouse.duckdb"
    conn = duckdb.connect(str(path))
    try:
        for table, rows in dataset.tables.items():
            columns = dataset.columns_for(table)
            types = {}
            for c in columns:
                present = [r.get(c) for r in rows if r.get(c) is not None]
                types[c] = (
                    "INTEGER"
                    if present and all(isinstance(v, int) for v in present)
                    else "DOUBLE"
                    if present and all(isinstance(v, (int, float)) for v in present)
                    else "VARCHAR"
                )
            cols = ", ".join(f'"{c}" {types[c]}' for c in columns)
            conn.execute(f'CREATE TABLE "{table}" ({cols})')
            if rows:
                placeholders = ", ".join("?" for _ in columns)
                conn.executemany(
                    f'INSERT INTO "{table}" VALUES ({placeholders})',
                    [tuple(r.get(c) for c in columns) for r in rows],
                )
    finally:
        conn.close()
    return path


def test_pushdown_executes_the_same_sql_as_the_in_memory_sandbox(tmp_path):
    from crosscheck.duckdb_backend import DuckDBBackend
    from crosscheck.tools.sql import SQLSandbox

    dataset = Dataset(
        name="mini",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "enterprise", "created_at": "2026-07-05"},
                {"order_id": "O-2", "segment": "enterprise", "created_at": "2026-08-05"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 2, "unit_price": 10.0},
                {"order_id": "O-2", "qty": 1, "unit_price": 20.0},
            ],
            "refunds": [{"order_id": "O-1", "amount": 3.0}],
        },
    )
    path = _duckdb_file(tmp_path, dataset)
    sql = rigorous_revenue_sql({})
    with SQLSandbox(dataset) as sandbox, DuckDBBackend(path) as backend:
        assert float(backend.execute(sql).scalar()) == pytest.approx(
            float(sandbox.execute(sql).scalar()), abs=0.01
        )


def test_backend_is_read_only_and_blocks_writes_and_comment_only_constants(tmp_path):
    from crosscheck.duckdb_backend import DuckDBBackend

    dataset = Dataset(name="mini", tables={"orders": [{"order_id": "O-1", "amount": 10.0}]})
    path = _duckdb_file(tmp_path, dataset)
    with DuckDBBackend(path) as backend:
        assert backend.uses_dataset("SELECT COUNT(*) FROM orders") is True
        assert backend.uses_dataset("SELECT 97653.58 AS net_revenue /* orders */") is False
        with pytest.raises(SQLError):
            backend.execute("DELETE FROM orders")
        with pytest.raises(SQLError):
            backend.execute("ATTACH 'other.duckdb'")


def test_challenge_copies_reject_canned_sql_and_accept_a_real_derivation(tmp_path):
    from crosscheck.duckdb_backend import DuckDBBackend

    dataset = Dataset(
        name="mini",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "enterprise", "created_at": "2026-07-05"},
                {"order_id": "O-2", "segment": "enterprise", "created_at": "2026-08-05"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 2, "unit_price": 10.0},
                {"order_id": "O-2", "qty": 1, "unit_price": 20.0},
            ],
            "refunds": [{"order_id": "O-1", "amount": 3.0}],
        },
    )
    path = _duckdb_file(tmp_path, dataset)
    sql = rigorous_revenue_sql({})
    def expected(ds):
        return float(recompute_metric(ds, metric="revenue")["value"])
    with DuckDBBackend(path) as backend:
        truth = float(backend.execute(sql).scalar())
        assert backend.derives_value(sql, truth, expected) is True
        assert (
            backend.derives_value(
                f"SELECT {truth} AS net_revenue FROM orders LIMIT 1", truth, expected
            )
            is False
        )
        # Temp challenge tables are cleaned up after every probe.
        assert backend.temp_tables() == []


def test_full_protocol_runs_against_a_duckdb_file(tmp_path):
    """DuckDB pushdown is a real backend for runs and receipt verification."""
    from crosscheck.config import Settings
    from crosscheck.duckdb_backend import DuckDBBackend
    from crosscheck.events import EventStore
    from crosscheck.models import RunStatus
    from crosscheck.orchestrator import Orchestrator
    from crosscheck.receipts import verify_receipt
    from crosscheck.store import RunStore

    dataset = demo_dataset()
    path = _duckdb_file(tmp_path, dataset)
    settings = Settings(
        duckdb_path=str(path), dataset_path=str(tmp_path / "no-csv-here"),
    )
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(settings, events, runs)
    from crosscheck.budget import Budget

    deps = orchestrator._deps(
        orchestrator._new_run("question", dataset, 0, "run_probe"), Budget()
    )
    assert isinstance(deps.toolbox.sql, DuckDBBackend)
    deps.toolbox.sql.close()
    outcome = orchestrator.start(
        "What was net revenue in Q3 for enterprise customers?",
        dataset,
        pace_ms=0,
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None
    assert outcome.answer.value == pytest.approx(97653.58, abs=0.01)
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    with DuckDBBackend(path) as backend:
        checks = verify_receipt(receipt, dataset, sql_sandbox=backend)
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]


def test_challenge_copies_keep_entity_keys_join_consistent(tmp_path):
    """Every table's cloned IDs must agree so joins scale with the copies."""
    from crosscheck.agents.analyst import rigorous_order_count_sql, rigorous_revenue_sql
    from crosscheck.duckdb_backend import DuckDBBackend

    dataset = demo_dataset()
    path = _duckdb_file(tmp_path, dataset)
    filters = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    with DuckDBBackend(path) as backend:
        for sql in (rigorous_order_count_sql(filters), rigorous_revenue_sql(filters)):
            value = float(backend.execute(sql).scalar())
            assert backend.derives_value(sql, value, probes=2) is True


def test_challenge_copies_do_not_collide_with_numeric_ids(tmp_path):
    """Remapped ids must shift above every existing id, not into it."""
    from crosscheck.duckdb_backend import DuckDBBackend

    # Any offset in the old 1000..10000 range collides the remapped id 1 with
    # one of these originals; the shifted remapping must keep every id unique.
    ids = [1, *range(1001, 10002)]
    dataset = Dataset(
        name="numeric-ids",
        tables={
            "orders": [
                {"order_id": value, "segment": "smb", "created_at": "2026-07-01"}
                for value in ids
            ]
        },
    )
    path = _duckdb_file(tmp_path, dataset)
    with DuckDBBackend(path) as backend:
        assert (
            backend.derives_value(
                "SELECT COUNT(DISTINCT order_id) FROM orders", float(len(ids)), probes=1
            )
            is True
        )
        backend._challenge_tables()
        try:
            duplicates = backend.execute(
                "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM orders"
            ).scalar()
            assert int(duplicates) == 0
        finally:
            backend._drop_challenge_tables()


def test_backend_error_paths_are_reported_not_crashed(tmp_path):
    from crosscheck.duckdb_backend import DuckDBBackend

    with pytest.raises(SQLError, match="no DuckDB database"):
        DuckDBBackend(tmp_path / "missing.duckdb")
    empty = tmp_path / "empty.duckdb"
    pytest.importorskip("duckdb").connect(str(empty)).close()
    with pytest.raises(SQLError, match="no tables"):
        DuckDBBackend(empty)

    dataset = Dataset(name="mini", tables={"orders": [{"order_id": "O-1", "amount": 10.0}]})
    (tmp_path / "valid").mkdir()
    path = _duckdb_file(tmp_path / "valid", dataset)
    backend = DuckDBBackend(path)
    assert backend.derives_value("SELECT no_such_column FROM orders", 0.0) is False
    backend.close()
    assert backend.uses_dataset("SELECT COUNT(*) FROM orders") is False
    with pytest.raises(SQLError, match="closed"):
        backend.execute("SELECT COUNT(*) FROM orders")
    with pytest.raises(SQLError, match="closed"):
        backend.snapshot()
