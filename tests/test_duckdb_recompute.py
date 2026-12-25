"""Streaming DuckDB recompute must match the canonical Python row walk."""

from __future__ import annotations

import pytest

from crosscheck.dataset import Dataset, demo_dataset, demo_saas_dataset
from crosscheck.duckdb_backend import DuckDBBackend
from crosscheck.duckdb_recompute import duckdb_recompute_value
from crosscheck.tools.recompute import recompute_metric

ORDERS_FILTERS = [
    {},
    {"segment": "enterprise"},
    {"start": "2026-07-01", "end": "2026-09-30"},
    {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30", "status": "completed"},
    {"region": "EMEA"},
]
SAAS_FILTERS = [
    {},
    {"segment": "enterprise"},
    {"region": "NA"},
    {"segment": "smb", "region": "APAC"},
]


def _write_duckdb(path, dataset: Dataset) -> None:
    import duckdb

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


@pytest.mark.parametrize("metric", ["revenue", "order_count", "aov"])
@pytest.mark.parametrize("filters", ORDERS_FILTERS)
def test_duckdb_recompute_matches_python_orders(tmp_path, metric, filters):
    dataset = demo_dataset(n_orders=80)
    path = tmp_path / "orders.duckdb"
    _write_duckdb(path, dataset)
    with DuckDBBackend(path) as backend:
        value = duckdb_recompute_value(backend._conn, metric, filters)
        assert value == pytest.approx(
            recompute_metric(dataset, metric=metric, **filters)["value"], abs=0.01
        )


@pytest.mark.parametrize("filters", SAAS_FILTERS)
def test_duckdb_recompute_matches_python_mrr(tmp_path, filters):
    dataset = demo_saas_dataset()
    path = tmp_path / "saas.duckdb"
    _write_duckdb(path, dataset)
    with DuckDBBackend(path) as backend:
        value = duckdb_recompute_value(backend._conn, "mrr", filters)
        assert value == pytest.approx(
            recompute_metric(dataset, metric="mrr", **filters)["value"], abs=0.01
        )


@pytest.mark.parametrize("metric", ["revenue", "order_count", "aov"])
def test_duckdb_recompute_matches_on_challenge_copies(tmp_path, metric):
    """In-DB challenge tables are evaluated without materialising Python copies."""
    dataset = demo_dataset(n_orders=50)
    path = tmp_path / "orders.duckdb"
    _write_duckdb(path, dataset)
    filters = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    with DuckDBBackend(path) as backend:
        backend._challenge_tables()
        value = duckdb_recompute_value(backend._conn, metric, filters)
        expected = recompute_metric(backend.snapshot(), metric=metric, **filters)["value"]
        assert value == pytest.approx(expected, abs=0.01)
