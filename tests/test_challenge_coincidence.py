"""A random challenge copy can land on a non-zero baseline by pure chance.

The derivation guard must retry that ambiguous draw with a fresh challenge copy
instead of rejecting a legitimate query; a constant query still fails every draw.
"""

from __future__ import annotations

import pytest

from crosscheck.dataset import demo_dataset
from crosscheck.duckdb_backend import DuckDBBackend
from crosscheck.duckdb_export import write_duckdb
from crosscheck.tools.sql import SQLSandbox, probe_ambiguous


def test_ambiguous_means_coincidence_only_on_non_zero_baseline():
    assert probe_ambiguous(100.0, 100.0) is True
    assert probe_ambiguous(100.005, 100.0) is True
    assert probe_ambiguous(100.0, 0.0) is False
    assert probe_ambiguous(200.0, 100.0) is False


def test_sqlite_retries_an_ambiguous_challenge_draw(monkeypatch):
    dataset = demo_dataset()
    sandbox = SQLSandbox(dataset)
    original = sandbox._perturbed_dataset
    calls = {"n": 0}

    def coincident_then_real():
        calls["n"] += 1
        # First two draws accidentally equal the baseline (COUNT(*) unchanged).
        if calls["n"] <= 2:
            return dataset
        return original()

    monkeypatch.setattr(sandbox, "_perturbed_dataset", coincident_then_real)
    try:
        baseline = float(sandbox.execute("SELECT COUNT(*) FROM orders").scalar())
        assert sandbox.derives_value("SELECT COUNT(*) FROM orders", baseline, probes=2) is True
        assert calls["n"] == 4
    finally:
        sandbox.close()


def test_sqlite_constant_still_fails_when_every_draw_is_ambiguous():
    dataset = demo_dataset()
    sandbox = SQLSandbox(dataset)
    try:
        baseline = float(sandbox.execute("SELECT COUNT(*) FROM orders").scalar())
    finally:
        sandbox.close()
    # A constant that always returns the baseline would otherwise look "unchanged"
    # forever; the bounded retry loop must still reject it.
    sandbox = SQLSandbox(dataset)
    calls = {"n": 0}

    def same_dataset():
        calls["n"] += 1
        return dataset

    sandbox._perturbed_dataset = same_dataset  # type: ignore[method-assign]
    try:
        assert (
            sandbox.derives_value(
                f"SELECT {baseline} AS n FROM orders LIMIT 1", baseline, probes=2
            )
            is False
        )
        assert calls["n"] == 4
    finally:
        sandbox.close()


def test_duckdb_retries_an_ambiguous_challenge_draw(tmp_path, monkeypatch):
    import crosscheck.duckdb_backend as backend_module

    dataset = demo_dataset(n_orders=50)
    path = write_duckdb(dataset, tmp_path / "warehouse.duckdb")
    outcomes = iter([False, False, True, True, True])
    monkeypatch.setattr(
        backend_module, "probe_agrees", lambda *_args, **_kwargs: next(outcomes)
    )
    monkeypatch.setattr(backend_module, "probe_ambiguous", lambda *_args, **_kwargs: True)
    with DuckDBBackend(path) as backend:
        value = float(backend.execute("SELECT COUNT(*) FROM orders").scalar())
        assert backend.derives_value("SELECT COUNT(*) FROM orders", value, probes=2) is True
        assert backend.temp_tables() == []


@pytest.mark.parametrize("n", [20, 21, 31])
def test_small_demo_datasets_verify_without_false_rejection(n):
    dataset = demo_dataset(n_orders=n)
    sandbox = SQLSandbox(dataset)
    try:
        sql = "SELECT ROUND(SUM(oi.qty * oi.unit_price), 2) FROM order_items oi"
        value = float(sandbox.execute(sql).scalar())
        assert sandbox.derives_value(sql, value, probes=2) is True
    finally:
        sandbox.close()
