"""The metric contract: both methods must match an answer known by construction.

The protocol accepts when two methods agree, but agreement alone cannot catch a
shared wrong definition. These datasets are built from a plan, so the expected
answer is computed from the plan - a third source of truth - and both the SQL
method and the independent recompute are checked against it.
"""

from __future__ import annotations

import random

import pytest

from crosscheck.agents.analyst import (
    rigorous_aov_sql,
    rigorous_mrr_sql,
    rigorous_order_count_sql,
    rigorous_revenue_sql,
)
from crosscheck.dataset import Dataset
from crosscheck.tools.recompute import recompute_metric
from crosscheck.tools.sql import SQLSandbox

PRICES = (10.0, 25.5, 99.99, 240.0)


def build_warehouse(seed: int, n_orders: int = 30) -> tuple[Dataset, dict[str, float]]:
    """Build orders/items/refunds from a plan and return the plan's own totals."""
    rng = random.Random(seed)
    orders, items, refunds = [], [], []
    revenue = 0.0
    counted = 0
    for i in range(n_orders):
        oid = f"O-{i:04d}"
        segment = rng.choice(["enterprise", "midmarket", "smb"])
        created = f"2026-{rng.randint(1, 6):02d}-{rng.randint(1, 28):02d}"
        orders.append(
            {
                "order_id": oid,
                "segment": segment,
                "created_at": created,
                "status": rng.choice(["completed", "cancelled", "refunded"]),
                "region": rng.choice(["NA", "EMEA", "APAC"]),
            }
        )
        item_total = 0.0
        for _ in range(rng.randint(0, 3)):
            qty = rng.randint(1, 4)
            price = rng.choice(PRICES)
            items.append(
                {"order_id": oid, "qty": qty, "unit_price": price, "product_id": "P"}
            )
            item_total += qty * price
        refund_total = 0.0
        # Refunds only attach to real (item-bearing) orders, plus one anomaly below.
        if item_total and rng.random() < 0.5:
            for _ in range(rng.randint(1, 3)):
                amount = round(rng.uniform(5, 60), 2)
                refunds.append({"order_id": oid, "amount": amount, "reason": "damaged"})
                refund_total += amount
        if item_total:
            counted += 1
            revenue += item_total - refund_total
    return (
        Dataset(
            name=f"contract-{seed}",
            tables={"orders": orders, "order_items": items, "refunds": refunds},
        ),
        {
            "revenue": revenue,
            "order_count": float(counted),
            "aov": revenue / counted if counted else 0.0,
        },
    )


@pytest.mark.parametrize("seed", [1, 2, 3, 7, 11])
def test_both_methods_match_the_constructed_truth(seed: int):
    dataset, truth = build_warehouse(seed)
    methods = {
        "revenue": rigorous_revenue_sql,
        "order_count": rigorous_order_count_sql,
        "aov": rigorous_aov_sql,
    }
    sandbox = SQLSandbox(dataset)
    try:
        for metric, sql in methods.items():
            independent = recompute_metric(dataset, metric=metric)["value"]
            assert independent == pytest.approx(truth[metric], abs=0.01), metric
            sql_value = float(sandbox.execute(sql({})).scalar() or 0.0)
            assert sql_value == pytest.approx(truth[metric], abs=0.01), metric
    finally:
        sandbox.close()


def test_a_refund_without_items_is_visible_and_handled_the_same_way():
    """A malformed refund must not make the two methods disagree silently."""
    dataset = Dataset(
        name="anomaly",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "enterprise", "created_at": "2026-01-01"},
                {"order_id": "O-2", "segment": "enterprise", "created_at": "2026-01-02"},
            ],
            "order_items": [{"order_id": "O-1", "qty": 2, "unit_price": 10.0}],
            "refunds": [
                {"order_id": "O-1", "amount": 5.0},
                {"order_id": "O-2", "amount": 7.0},  # no items: anomalous
            ],
        },
    )
    independent = recompute_metric(dataset, metric="revenue")
    sandbox = SQLSandbox(dataset)
    try:
        sql_value = float(sandbox.execute(rigorous_revenue_sql({})).scalar() or 0.0)
    finally:
        sandbox.close()
    assert independent["refunds_without_items"] == 1
    assert independent["value"] == pytest.approx(15.0, abs=0.01)  # 20 - 5
    assert sql_value == pytest.approx(independent["value"], abs=0.01)


def build_saas(seed: int) -> tuple[Dataset, float]:
    rng = random.Random(seed)
    accounts, subscriptions = [], []
    expected = 0.0
    for i in range(15):
        aid = f"A-{i:03d}"
        accounts.append({"account_id": aid, "segment": rng.choice(["enterprise", "smb"])})
        latest_key = ("", "")
        latest_mrr = 0.0
        for k in range(rng.randint(1, 4)):
            sid = f"S-{i}-{k}"
            effective = f"2026-0{rng.randint(1, 9)}-{rng.randint(1, 28):02d}"
            mrr = round(rng.uniform(10, 500), 2)
            subscriptions.append(
                {
                    "subscription_id": sid,
                    "account_id": aid,
                    "mrr": mrr,
                    "effective_at": effective,
                }
            )
            if (effective, sid) > latest_key:
                latest_key, latest_mrr = (effective, sid), mrr
        expected += latest_mrr
    return (
        Dataset(name=f"saas-{seed}", tables={"accounts": accounts, "subscriptions": subscriptions}),
        expected,
    )


@pytest.mark.parametrize("seed", [3, 5, 8])
def test_mrr_methods_match_the_constructed_truth(seed: int):
    dataset, expected = build_saas(seed)
    independent = recompute_metric(dataset, metric="mrr")["value"]
    assert independent == pytest.approx(expected, abs=0.01)
    sandbox = SQLSandbox(dataset)
    try:
        sql_value = float(sandbox.execute(rigorous_mrr_sql({})).scalar() or 0.0)
    finally:
        sandbox.close()
    assert sql_value == pytest.approx(expected, abs=0.01)


def expected_from_rows(dataset: Dataset, filters: dict[str, str]) -> dict[str, float]:
    """The definition written straight from the business rules, not from either method."""
    segment, start, end = filters.get("segment"), filters.get("start"), filters.get("end")
    status, region = filters.get("status"), filters.get("region")
    orders = {
        str(o["order_id"]): o
        for o in dataset.table("orders")
        if (not segment or o.get("segment") == segment)
        and (not start or str(o.get("created_at", "")) >= start)
        and (not end or str(o.get("created_at", "")) <= end)
        and (not status or o.get("status") == status)
        and (not region or o.get("region") == region)
    }
    item_totals: dict[str, float] = {}
    item_rows: dict[str, int] = {}
    refund_totals: dict[str, float] = {}
    for item in dataset.table("order_items"):
        oid = str(item["order_id"])
        if oid in orders:
            item_totals[oid] = item_totals.get(oid, 0.0) + float(item["qty"]) * float(
                item["unit_price"]
            )
            item_rows[oid] = item_rows.get(oid, 0) + 1
    for refund in dataset.table("refunds"):
        oid = str(refund["order_id"])
        if oid in orders and item_rows.get(oid, 0):
            refund_totals[oid] = refund_totals.get(oid, 0.0) + float(refund["amount"])
    counted = [oid for oid in orders if item_rows.get(oid, 0)]
    revenue = sum(item_totals[oid] - refund_totals.get(oid, 0.0) for oid in counted)
    return {
        "revenue": revenue,
        "order_count": float(len(counted)),
        "aov": revenue / len(counted) if counted else 0.0,
    }


def _methods() -> dict:
    return {
        "revenue": rigorous_revenue_sql,
        "order_count": rigorous_order_count_sql,
        "aov": rigorous_aov_sql,
    }


@pytest.mark.parametrize("seed", [1, 4])
@pytest.mark.parametrize(
    "filters",
    [
        {"segment": "enterprise"},
        {"start": "2026-02-01", "end": "2026-05-31"},
        {"segment": "smb", "start": "2026-01-15"},
    ],
)
def test_both_methods_agree_under_filters(seed: int, filters: dict[str, str]):
    dataset, _ = build_warehouse(seed)
    truth = expected_from_rows(dataset, filters)
    sandbox = SQLSandbox(dataset)
    try:
        for metric, sql in _methods().items():
            independent = recompute_metric(dataset, metric=metric, **filters)["value"]
            assert independent == pytest.approx(truth[metric], abs=0.01), metric
            sql_value = float(sandbox.execute(sql(filters)).scalar() or 0.0)
            assert sql_value == pytest.approx(truth[metric], abs=0.01), metric
    finally:
        sandbox.close()


@pytest.mark.parametrize(
    "tables, note",
    [
        ({"orders": [], "order_items": [], "refunds": []}, "empty"),
        (
            {
                "orders": [{"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01"}],
                "order_items": [{"order_id": "O-1", "qty": 1, "unit_price": 10.0}],
                "refunds": [{"order_id": "O-1", "amount": 10.0}],
            },
            "fully refunded",
        ),
        (
            {
                "orders": [{"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01"}],
                "order_items": [{"order_id": "O-1", "qty": 1, "unit_price": 10.0}],
                "refunds": [{"order_id": "O-1", "amount": 15.0}],
            },
            "over-refunded",
        ),
        (
            {
                "orders": [{"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01"}],
                "order_items": [{"order_id": "O-9", "qty": 1, "unit_price": 10.0}],
                "refunds": [],
            },
            "item for a missing order",
        ),
    ],
)
def test_both_methods_agree_on_edge_cases(tables: dict, note: str):
    columns = {
        "orders": ["order_id", "segment", "created_at"],
        "order_items": ["order_id", "qty", "unit_price"],
        "refunds": ["order_id", "amount"],
    }
    dataset = Dataset(name="edge", tables=tables, columns=columns)
    truth = expected_from_rows(dataset, {})
    sandbox = SQLSandbox(dataset)
    try:
        for metric, sql in _methods().items():
            independent = recompute_metric(dataset, metric=metric)["value"]
            assert independent == pytest.approx(truth[metric], abs=0.01), (note, metric)
            sql_value = float(sandbox.execute(sql({})).scalar() or 0.0)
            assert sql_value == pytest.approx(truth[metric], abs=0.01), (note, metric)
    finally:
        sandbox.close()


def test_the_naive_query_is_wrong_by_construction():
    """The fan-out hazard is intrinsic, not a property of the demo seed."""
    from crosscheck.agents.analyst import naive_revenue_sql

    dataset = Dataset(
        name="fanout",
        tables={
            "orders": [{"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01"}],
            "order_items": [
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
            ],
            "refunds": [
                {"order_id": "O-1", "amount": 3.0},
                {"order_id": "O-1", "amount": 3.0},
            ],
        },
        columns={
            "orders": ["order_id", "segment", "created_at"],
            "order_items": ["order_id", "qty", "unit_price"],
            "refunds": ["order_id", "amount"],
        },
    )
    truth = expected_from_rows(dataset, {})
    assert truth["revenue"] == pytest.approx(14.0)  # 20 - 6
    sandbox = SQLSandbox(dataset)
    try:
        naive = float(sandbox.execute(naive_revenue_sql({})).scalar() or 0.0)
        rigorous = float(sandbox.execute(rigorous_revenue_sql({})).scalar() or 0.0)
    finally:
        sandbox.close()
    assert naive == pytest.approx(28.0)  # items counted twice, refunds counted twice
    assert rigorous == pytest.approx(14.0)


@pytest.mark.parametrize("metric", ["revenue", "order_count", "aov", "mrr"])
def test_the_independent_method_never_runs_sql(metric: str, monkeypatch):
    """Independence in practice: the second method does not use the first's engine."""
    from crosscheck.dataset import demo_dataset, demo_saas_dataset
    from crosscheck.tools.sql import SQLSandbox

    def boom(self, sql):
        raise AssertionError("the independent method must not execute SQL")

    monkeypatch.setattr(SQLSandbox, "execute", boom)
    dataset = demo_saas_dataset() if metric == "mrr" else demo_dataset()
    evidence = recompute_metric(dataset, metric=metric)
    assert evidence["method"] == "recompute"
    assert evidence["value"] >= 0


def _mrr_pair(dataset: Dataset, filters: dict[str, str] | None = None) -> tuple[float, float]:
    filters = filters or {}
    sandbox = SQLSandbox(dataset)
    try:
        sql_value = float(sandbox.execute(rigorous_mrr_sql(filters)).scalar() or 0.0)
    finally:
        sandbox.close()
    return recompute_metric(dataset, metric="mrr", **filters)["value"], sql_value


def test_mrr_segment_filter_agrees():
    dataset = Dataset(
        name="segments",
        tables={
            "accounts": [
                {"account_id": "A-1", "segment": "enterprise"},
                {"account_id": "A-2", "segment": "smb"},
            ],
            "subscriptions": [
                {"subscription_id": "S-1", "account_id": "A-1", "mrr": 100.0,
                 "effective_at": "2026-01-01"},
                {"subscription_id": "S-2", "account_id": "A-1", "mrr": 120.0,
                 "effective_at": "2026-02-01"},
                {"subscription_id": "S-3", "account_id": "A-2", "mrr": 40.0,
                 "effective_at": "2026-01-05"},
            ],
        },
    )
    assert recompute_metric(dataset, metric="mrr", segment="enterprise")["value"] == 120.0
    sandbox = SQLSandbox(dataset)
    try:
        sql_value = float(
            sandbox.execute(rigorous_mrr_sql({"segment": "enterprise"})).scalar() or 0.0
        )
    finally:
        sandbox.close()
    assert sql_value == 120.0


def test_mrr_ties_are_broken_the_same_way():
    """Two rows with the same effective_at: the higher subscription id wins in both."""
    dataset = Dataset(
        name="ties",
        tables={
            "accounts": [{"account_id": "A-1", "segment": "smb"}],
            "subscriptions": [
                # the higher id wins the tie even though it has the lower MRR,
                # so neither method can be picking the maximum value
                {"subscription_id": "S-2", "account_id": "A-1", "mrr": 250.0,
                 "effective_at": "2026-01-01"},
                {"subscription_id": "S-9", "account_id": "A-1", "mrr": 100.0,
                 "effective_at": "2026-01-01"},
            ],
        },
    )
    independent, sql_value = _mrr_pair(dataset)
    assert independent == 100.0
    assert sql_value == independent


def test_mrr_ignores_subscriptions_for_unknown_accounts():
    dataset = Dataset(
        name="orphans",
        tables={
            "accounts": [{"account_id": "A-1", "segment": "smb"}],
            "subscriptions": [
                {"subscription_id": "S-1", "account_id": "A-1", "mrr": 100.0,
                 "effective_at": "2026-01-01"},
                {"subscription_id": "S-2", "account_id": "A-9", "mrr": 999.0,
                 "effective_at": "2026-02-01"},
            ],
        },
    )
    independent, sql_value = _mrr_pair(dataset)
    assert independent == 100.0
    assert sql_value == independent


def _write_sqlite(path, dataset: Dataset) -> None:
    import sqlite3

    conn = sqlite3.connect(path)
    try:
        for table, rows in dataset.tables.items():
            columns = dataset.columns_for(table)
            conn.execute(f'CREATE TABLE "{table}" ({", ".join(columns)})')
            placeholders = ", ".join("?" for _ in columns)
            conn.executemany(
                f'INSERT INTO "{table}" VALUES ({placeholders})',
                [tuple(row[c] for c in columns) for row in rows],
            )
        conn.commit()
    finally:
        conn.close()


def test_the_contract_holds_on_a_sqlite_source(tmp_path):
    from crosscheck.dataset import load_dataset

    dataset, truth = build_warehouse(2)
    db = tmp_path / "contract.db"
    _write_sqlite(db, dataset)
    loaded = load_dataset(db)
    assert loaded.sha256() == dataset.sha256()
    sandbox = SQLSandbox(loaded)
    try:
        for metric, sql in _methods().items():
            independent = recompute_metric(loaded, metric=metric)["value"]
            assert independent == pytest.approx(truth[metric], abs=0.01), metric
            sql_value = float(sandbox.execute(sql({})).scalar() or 0.0)
            assert sql_value == pytest.approx(truth[metric], abs=0.01), metric
    finally:
        sandbox.close()


def test_the_revenue_definition_counts_every_order_status():
    """Pinned definition: net revenue is booked revenue; `status` is a label, not a filter.

    Both methods share this assumption, which is exactly why it is a test: changing the
    definition must change both implementations and this test together, never one by
    accident.
    """
    dataset = Dataset(
        name="statuses",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01",
                 "status": "completed"},
                {"order_id": "O-2", "segment": "smb", "created_at": "2026-01-02",
                 "status": "cancelled"},
                {"order_id": "O-3", "segment": "smb", "created_at": "2026-01-03",
                 "status": "refunded"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-2", "qty": 1, "unit_price": 20.0},
                {"order_id": "O-3", "qty": 1, "unit_price": 30.0},
            ],
            "refunds": [{"order_id": "O-3", "amount": 5.0}],
        },
        columns={
            "orders": ["order_id", "segment", "created_at", "status"],
            "order_items": ["order_id", "qty", "unit_price"],
            "refunds": ["order_id", "amount"],
        },
    )
    assert recompute_metric(dataset, metric="revenue")["value"] == pytest.approx(55.0)
    sandbox = SQLSandbox(dataset)
    try:
        sql_value = float(sandbox.execute(rigorous_revenue_sql({})).scalar() or 0.0)
    finally:
        sandbox.close()
    assert sql_value == pytest.approx(55.0)


def test_both_methods_agree_on_a_status_filter():
    """Status is a filter, so the two methods must apply it identically."""
    dataset = Dataset(
        name="statuses",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01",
                 "status": "completed"},
                {"order_id": "O-2", "segment": "smb", "created_at": "2026-01-02",
                 "status": "cancelled"},
                {"order_id": "O-3", "segment": "smb", "created_at": "2026-01-03",
                 "status": "refunded"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-1", "qty": 1, "unit_price": 5.0},
                {"order_id": "O-2", "qty": 1, "unit_price": 20.0},
                {"order_id": "O-3", "qty": 1, "unit_price": 30.0},
            ],
            "refunds": [{"order_id": "O-3", "amount": 5.0}],
        },
        columns={
            "orders": ["order_id", "segment", "created_at", "status"],
            "order_items": ["order_id", "qty", "unit_price"],
            "refunds": ["order_id", "amount"],
        },
    )
    truth = {"completed": 15.0, "cancelled": 20.0, "refunded": 25.0}
    methods = _methods()
    sandbox = SQLSandbox(dataset)
    try:
        for status, expected in truth.items():
            for metric in ("revenue", "order_count", "aov"):
                independent = recompute_metric(
                    dataset, metric=metric, status=status
                )["value"]
                sql_value = float(
                    sandbox.execute(methods[metric]({"status": status})).scalar() or 0.0
                )
                if metric == "order_count":
                    assert independent == sql_value == 1.0
                elif metric == "aov":
                    assert independent == pytest.approx(expected, abs=0.01)
                    assert sql_value == pytest.approx(expected, abs=0.01)
                else:
                    assert independent == pytest.approx(expected, abs=0.01), status
                    assert sql_value == pytest.approx(expected, abs=0.01), status
    finally:
        sandbox.close()


@pytest.mark.parametrize("seed", [1, 4])
def test_both_methods_agree_with_status_segment_and_dates(seed: int):
    filters = {
        "segment": "enterprise",
        "start": "2026-02-01",
        "end": "2026-05-31",
        "status": "completed",
    }
    dataset, _ = build_warehouse(seed)
    truth = expected_from_rows(dataset, filters)
    assert truth["order_count"] > 0  # the case is not vacuous
    sandbox = SQLSandbox(dataset)
    try:
        for metric, sql in _methods().items():
            independent = recompute_metric(dataset, metric=metric, **filters)["value"]
            assert independent == pytest.approx(truth[metric], abs=0.01), metric
            sql_value = float(sandbox.execute(sql(filters)).scalar() or 0.0)
            assert sql_value == pytest.approx(truth[metric], abs=0.01), metric
    finally:
        sandbox.close()


def test_the_contract_holds_on_a_sqlite_source_with_filters(tmp_path):
    from crosscheck.dataset import load_dataset

    dataset, _ = build_warehouse(3)
    db = tmp_path / "contract.db"
    _write_sqlite(db, dataset)
    loaded = load_dataset(db)
    filters = {"status": "completed"}
    truth = expected_from_rows(loaded, filters)
    assert truth["order_count"] > 0
    sandbox = SQLSandbox(loaded)
    try:
        for metric, sql in _methods().items():
            independent = recompute_metric(loaded, metric=metric, **filters)["value"]
            assert independent == pytest.approx(truth[metric], abs=0.01), metric
            sql_value = float(sandbox.execute(sql(filters)).scalar() or 0.0)
            assert sql_value == pytest.approx(truth[metric], abs=0.01), metric
    finally:
        sandbox.close()


def test_mrr_segment_tie_and_orphan_together():
    dataset = Dataset(
        name="combined",
        tables={
            "accounts": [
                {"account_id": "A-1", "segment": "enterprise"},
                {"account_id": "A-2", "segment": "smb"},
            ],
            "subscriptions": [
                # tie on effective_at: the higher id wins even with the lower MRR
                {"subscription_id": "S-2", "account_id": "A-1", "mrr": 250.0,
                 "effective_at": "2026-01-01"},
                {"subscription_id": "S-5", "account_id": "A-1", "mrr": 100.0,
                 "effective_at": "2026-01-01"},
                {"subscription_id": "S-3", "account_id": "A-2", "mrr": 40.0,
                 "effective_at": "2026-02-01"},
                {"subscription_id": "S-9", "account_id": "A-9", "mrr": 999.0,
                 "effective_at": "2026-03-01"},
            ],
        },
    )
    independent, sql_value = _mrr_pair(dataset, {"segment": "enterprise"})
    assert independent == 100.0
    assert sql_value == independent


def _duckdb(dataset: Dataset):
    """The same tables in a different engine, for a differential check."""
    import duckdb

    conn = duckdb.connect()
    for table, rows in dataset.tables.items():
        columns = dataset.columns_for(table)
        types = []
        for column in columns:
            values = [row.get(column) for row in rows]
            if values and all(isinstance(v, int) for v in values):
                types.append(f'"{column}" BIGINT')
            elif values and all(isinstance(v, (int, float)) for v in values):
                types.append(f'"{column}" DOUBLE')
            else:
                types.append(f'"{column}" VARCHAR')
        conn.execute(f'CREATE TABLE "{table}" ({", ".join(types)})')
        if rows:
            placeholders = ", ".join("?" for _ in columns)
            conn.executemany(
                f'INSERT INTO "{table}" VALUES ({placeholders})',
                [tuple(row.get(c) for c in columns) for row in rows],
            )
    return conn


@pytest.mark.parametrize("seed", [1, 4])
def test_duckdb_agrees_with_the_constructed_truth(seed: int):
    """A second SQL engine must get the same answer as the definition."""
    pytest.importorskip("duckdb")
    dataset, _ = build_warehouse(seed)
    filters = {"segment": "enterprise", "status": "completed"}
    truth = expected_from_rows(dataset, filters)
    conn = _duckdb(dataset)
    try:
        for metric, sql in _methods().items():
            value = float(conn.execute(sql(filters)).fetchone()[0] or 0.0)
            assert value == pytest.approx(truth[metric], abs=0.01), metric
    finally:
        conn.close()


def test_duckdb_agrees_on_mrr():
    pytest.importorskip("duckdb")
    dataset, expected = build_saas(5)
    conn = _duckdb(dataset)
    try:
        value = float(conn.execute(rigorous_mrr_sql({})).fetchone()[0] or 0.0)
    finally:
        conn.close()
    assert value == pytest.approx(expected, abs=0.01)


def test_mrr_ties_break_the_same_way_with_numeric_ids():
    """CSV ids may load as ints; the SQL must order them as text, like the recompute."""
    dataset = Dataset(
        name="numeric-ties",
        tables={
            "accounts": [{"account_id": "A-1", "segment": "smb"}],
            "subscriptions": [
                {"subscription_id": 9, "account_id": "A-1", "mrr": 100.0,
                 "effective_at": "2026-01-01"},
                {"subscription_id": 10, "account_id": "A-1", "mrr": 200.0,
                 "effective_at": "2026-01-01"},
            ],
        },
    )
    independent, sql_value = _mrr_pair(dataset)
    assert independent == 100.0  # "9" > "10" as text
    assert sql_value == independent


@pytest.mark.parametrize("seed", [1, 4])
def test_both_methods_agree_on_a_region_filter(seed: int):
    dataset, _ = build_warehouse(seed)
    filters = {"region": "EMEA", "status": "completed"}
    truth = expected_from_rows(dataset, filters)
    assert truth["order_count"] > 0
    sandbox = SQLSandbox(dataset)
    try:
        for metric, sql in _methods().items():
            independent = recompute_metric(dataset, metric=metric, **filters)["value"]
            assert independent == pytest.approx(truth[metric], abs=0.01), metric
            sql_value = float(sandbox.execute(sql(filters)).scalar() or 0.0)
            assert sql_value == pytest.approx(truth[metric], abs=0.01), metric
    finally:
        sandbox.close()


def test_mrr_region_filter_agrees():
    dataset = Dataset(
        name="regions",
        tables={
            "accounts": [
                {"account_id": "A-1", "segment": "smb", "region": "EMEA"},
                {"account_id": "A-2", "segment": "smb", "region": "NA"},
            ],
            "subscriptions": [
                {"subscription_id": "S-1", "account_id": "A-1", "mrr": 100.0,
                 "effective_at": "2026-01-01"},
                {"subscription_id": "S-2", "account_id": "A-2", "mrr": 40.0,
                 "effective_at": "2026-01-01"},
            ],
        },
    )
    independent, sql_value = _mrr_pair(dataset, {"region": "EMEA"})
    assert independent == 100.0
    assert sql_value == independent


def test_the_two_engines_round_money_the_same_way():
    """The one-cent tolerance assumes Python's round and SQLite's ROUND agree."""
    import sqlite3

    conn = sqlite3.connect(":memory:")
    try:
        for value in (n / 10 for n in range(1, 5000)):
            sql = conn.execute("SELECT ROUND(?, 2)", (value,)).fetchone()[0]
            assert abs(round(value, 2) - sql) < 1e-9, value
    finally:
        conn.close()
