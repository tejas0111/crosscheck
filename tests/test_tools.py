"""Tool guardrails: the sandbox is read-only, bounded, and the second method is real."""

from __future__ import annotations

import pytest

from crosscheck.agents.analyst import (
    naive_revenue_sql,
    naive_sql,
    rigorous_revenue_sql,
    rigorous_sql,
)
from crosscheck.dataset import demo_dataset, demo_saas_dataset
from crosscheck.tools.recompute import recompute_metric, recompute_revenue
from crosscheck.tools.sql import SQLError, SQLSandbox

FILTERS = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}


def test_string_literals_do_not_trigger_the_forbidden_keyword_denylist():
    with SQLSandbox(demo_dataset()) as sandbox:
        result = sandbox.execute(
            "SELECT COUNT(*) FROM orders WHERE status != 'delete'"
        )
        assert result.scalar() is not None


def test_branch_predicates_and_type_specs_do_not_false_positive():
    from crosscheck.tools.sql import has_constant_case_branch

    rigorous = rigorous_revenue_sql(FILTERS)
    ok = (
        "SELECT CASE WHEN COUNT(*) > 0 THEN (CAST("
        f"({rigorous}) AS DECIMAL(10,2)) + "
        "(SELECT COUNT(*) FROM order_items WHERE unit_price > 10.00)) "
        "ELSE 0 END FROM orders"
    )
    assert has_constant_case_branch(ok) is False
    assert has_constant_case_branch(ok.replace("ELSE 0", "ELSE 97653.58")) is True


def test_numeric_string_cast_branch_is_rejected():
    from crosscheck.tools.sql import has_constant_case_branch

    rigorous = rigorous_revenue_sql(FILTERS)
    sql = (
        "SELECT CASE WHEN (SELECT COUNT(*) FROM orders) = 620 "
        f"THEN ({rigorous}) ELSE CAST('97653.58' AS REAL) END FROM orders LIMIT 1"
    )
    assert has_constant_case_branch(sql) is True


def test_perturbed_values_keep_baseline_decimal_precision():
    """A decimal-place fingerprint would let canned SQL recognise challenge copies."""
    from crosscheck.tools.sql import SQLSandbox

    dataset = demo_dataset()
    sandbox = SQLSandbox(dataset)
    try:
        perturbed = sandbox._perturbed_dataset()
        for table, rows in dataset.tables.items():
            numeric = {
                c
                for c in dataset.columns_for(table)
                if any(
                    isinstance(r.get(c), (int, float)) and not isinstance(r.get(c), bool)
                    for r in rows
                )
            }
            for row in perturbed.tables[table]:
                for col in numeric:
                    value = row.get(col)
                    if value is not None:
                        assert round(float(value), 2) == float(value)
    finally:
        sandbox.close()


def test_scientific_notation_answer_construction_is_rejected():
    from crosscheck.tools.sql import has_constant_case_branch

    rigorous = rigorous_revenue_sql(FILTERS)
    sql = (
        "SELECT CASE WHEN (SELECT COUNT(*) FROM orders) > 620 THEN "
        f"({rigorous}) ELSE 9e4+7e3+6e2+5e1+3+0.58 END AS net_revenue FROM orders LIMIT 1"
    )
    assert has_constant_case_branch(sql) is True


def test_between_in_and_arithmetic_offsets_do_not_trigger_the_literal_guard():
    from crosscheck.tools.sql import has_constant_case_branch

    for sql in (
        "SELECT SUM(oi.qty * oi.unit_price) FROM order_items oi "
        "WHERE oi.unit_price BETWEEN 100 AND 200",
        "SELECT SUM(oi.qty * oi.unit_price) FROM order_items oi "
        "WHERE oi.unit_price IN (100, 200, 300)",
        "SELECT SUM(oi.qty * oi.unit_price) - 1000 FROM order_items oi",
    ):
        assert has_constant_case_branch(sql) is False, sql


def test_division_and_percentage_scale_factors_do_not_trigger_the_literal_guard():
    from crosscheck.tools.sql import has_constant_case_branch

    assert (
        has_constant_case_branch(
            "SELECT ROUND(SUM(oi.qty * oi.unit_price) / 100, 2) FROM order_items oi"
        )
        is False
    )
    assert (
        has_constant_case_branch(
            "SELECT ROUND(SUM(oi.qty * oi.unit_price) * 100, 2) FROM order_items oi"
        )
        is False
    )
    # A memorized large numerator must still be rejected even with a scale factor.
    assert (
        has_constant_case_branch(
            "SELECT IIF(COUNT(*) = 620, 97653 * 100 / 100 + 0.58, 0) FROM orders"
        )
        is True
    )


def test_cast_decimal_precision_does_not_trigger_the_literal_guard():
    from crosscheck.tools.sql import has_constant_case_branch

    assert (
        has_constant_case_branch(
            "SELECT CAST(SUM(oi.qty * oi.unit_price) AS DECIMAL(10,2)) "
            "FROM order_items oi"
        )
        is False
    )


def test_limit_and_offset_clauses_do_not_trigger_the_literal_guard():
    from crosscheck.tools.sql import has_constant_case_branch

    assert (
        has_constant_case_branch(
            "SELECT order_id FROM orders ORDER BY created_at LIMIT 100 OFFSET 20"
        )
        is False
    )


def test_integer_plus_decimal_answer_construction_is_rejected():
    from crosscheck.tools.sql import has_constant_case_branch

    rigorous = rigorous_revenue_sql(FILTERS)
    sql = (
        "SELECT IIF((SELECT COUNT(*) FROM order_items) > 1518, "
        f"({rigorous}), 97653 + 0.58) AS net_revenue FROM orders LIMIT 1"
    )
    assert has_constant_case_branch(sql) is True


def test_numeric_filter_thresholds_do_not_trigger_the_literal_guard():
    from crosscheck.tools.sql import has_constant_case_branch

    assert (
        has_constant_case_branch(
            "SELECT SUM(oi.qty * oi.unit_price) FROM order_items oi "
            "WHERE oi.unit_price > 10.00"
        )
        is False
    )
    assert (
        has_constant_case_branch(
            "SELECT IIF(COUNT(*) = 620, 97653.58, 0) FROM orders"
        )
        is True
    )


@pytest.fixture(scope="module")
def dataset():
    return demo_dataset()


@pytest.fixture(scope="module")
def sandbox(dataset):
    return SQLSandbox(dataset)


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO orders (order_id) VALUES ('x')",
        "DROP TABLE orders",
        "ATTACH DATABASE '/tmp/x.db' AS x",
        "PRAGMA table_info(orders)",
        "UPDATE orders SET segment = 'x'",
        "SELECT 1; DROP TABLE orders",
        "",
    ],
)
def test_rejects_dangerous_statements(sandbox, sql):
    with pytest.raises(SQLError):
        sandbox.execute(sql)


def test_allows_select_and_cte(sandbox):
    assert sandbox.execute("SELECT COUNT(*) FROM orders").scalar() > 0
    assert sandbox.execute("WITH x AS (SELECT 1 AS n) SELECT n FROM x").scalar() == 1


def test_row_limit_is_enforced_and_flagged(dataset):
    result = SQLSandbox(dataset, row_limit=5).execute("SELECT * FROM orders")
    assert result.row_count == 5
    assert result.truncated is True


def test_time_limit_is_enforced(dataset):
    sandbox = SQLSandbox(dataset, time_limit_s=0.05)
    with pytest.raises(SQLError):
        sandbox.execute(
            "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL "
            "SELECT x + 1 FROM cnt WHERE x < 100000000) SELECT count(*) FROM cnt"
        )


def test_mutations_do_not_persist(dataset):
    sandbox = SQLSandbox(dataset)
    before = sandbox.execute("SELECT COUNT(*) FROM orders").scalar()
    with pytest.raises(SQLError):
        sandbox.execute("DELETE FROM orders")
    assert sandbox.execute("SELECT COUNT(*) FROM orders").scalar() == before


def test_recompute_is_independent_but_reconciles(dataset, sandbox):
    evidence = recompute_revenue(dataset, **FILTERS)
    naive = float(sandbox.execute(naive_revenue_sql(FILTERS)).scalar())
    rigorous = float(sandbox.execute(rigorous_revenue_sql(FILTERS)).scalar())

    # The evidence explains the naive number exactly...
    assert abs(naive - evidence["naive_join_net_value"]) <= 0.01
    # ...and agrees with the corrected query.
    assert abs(rigorous - evidence["value"]) <= 0.01
    # ...and the demo data really does fan out.
    assert evidence["naive_join_rows"] > evidence["item_rows"]
    assert evidence["orders_with_multiple_refunds"] > 0
    assert abs(naive - evidence["value"]) > 1.0


@pytest.mark.parametrize("metric", ["revenue", "order_count", "aov"])
def test_every_metric_disputes_then_reconciles(dataset, sandbox, metric):
    """The same protocol works because each metric has its own real hazard."""
    evidence = recompute_metric(dataset, metric, **FILTERS)
    naive = float(sandbox.execute(naive_sql(metric, FILTERS)).scalar())
    rigorous = float(sandbox.execute(rigorous_sql(metric, FILTERS)).scalar())

    # the evidence explains the naive number, and the corrected query matches it
    assert abs(naive - evidence["naive_join_value"]) <= 0.01, metric
    assert abs(rigorous - evidence["value"]) <= 0.01, metric
    # and the two methods genuinely disagree before the fix
    assert abs(naive - evidence["value"]) > 1.0, metric


def test_order_count_is_orders_not_rows(dataset):
    evidence = recompute_metric(dataset, "order_count", **FILTERS)
    assert evidence["value"] == evidence["orders_matched"]
    assert evidence["naive_join_value"] == evidence["naive_join_rows"]
    assert evidence["value"] < evidence["naive_join_value"]


def test_mrr_disputes_then_reconciles():
    saas = demo_saas_dataset()
    sandbox = SQLSandbox(saas)
    filters = {"segment": "enterprise"}
    evidence = recompute_metric(saas, "mrr", **filters)
    naive = float(sandbox.execute(naive_sql("mrr", filters)).scalar())
    rigorous = float(sandbox.execute(rigorous_sql("mrr", filters)).scalar())

    assert abs(naive - evidence["naive_join_value"]) <= 0.01
    assert abs(rigorous - evidence["value"]) <= 0.01
    assert abs(naive - evidence["value"]) > 1.0
    # the hazard is temporal: several rows per account
    assert evidence["accounts_with_multiple_rows"] > 1
    assert evidence["subscription_rows"] > evidence["accounts_matched"]


def test_mrr_latest_row_wins():
    saas = demo_saas_dataset()
    evidence = recompute_metric(saas, "mrr")
    latest = {}
    for row in saas.table("subscriptions"):
        key = (row["effective_at"], row["subscription_id"])
        current = latest.get(row["account_id"])
        if current is None or key > (current["effective_at"], current["subscription_id"]):
            latest[row["account_id"]] = row
    assert evidence["value"] == round(sum(r["mrr"] for r in latest.values()), 2)


def test_recompute_filters_actually_filter(dataset):
    everything = recompute_revenue(dataset)
    enterprise = recompute_revenue(dataset, segment="enterprise")
    assert enterprise["orders_matched"] < everything["orders_matched"]
    assert enterprise["value"] != everything["value"]


def test_recompute_is_deterministic(dataset):
    assert recompute_revenue(dataset, **FILTERS) == recompute_revenue(dataset, **FILTERS)


def test_the_sandbox_builds_its_database_once_per_run(dataset):
    """Rebuilding the whole warehouse for every query is pure waste."""
    sandbox = SQLSandbox(dataset)
    sandbox.execute("SELECT COUNT(*) FROM orders")
    builds = sandbox.builds
    sandbox.execute("SELECT COUNT(*) FROM orders")
    sandbox.execute("SELECT COUNT(*) FROM refunds")
    assert sandbox.builds == builds == 1
    sandbox.close()


def test_a_reused_sandbox_is_still_read_only(dataset):
    sandbox = SQLSandbox(dataset)
    assert sandbox.execute("SELECT COUNT(*) FROM orders").scalar() > 0
    with pytest.raises(SQLError):
        sandbox.execute("DELETE FROM orders")
    with pytest.raises(SQLError):
        sandbox.execute("CREATE TABLE sneaky (a INTEGER)")
    # the data is untouched and the connection still works
    assert sandbox.execute("SELECT COUNT(*) FROM orders").scalar() == len(dataset.table("orders"))
    sandbox.close()


def test_time_limit_applies_to_each_query_on_a_reused_sandbox(dataset):
    sandbox = SQLSandbox(dataset, time_limit_s=0.05)
    sandbox.execute("SELECT 1")
    with pytest.raises(SQLError):
        sandbox.execute(
            "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL "
            "SELECT x + 1 FROM cnt WHERE x < 100000000) SELECT count(*) FROM cnt"
        )
    # the deadline handler must not leak into the next query
    assert sandbox.execute("SELECT 2").scalar() == 2
    sandbox.close()


def test_a_query_that_does_not_read_the_dataset_is_rejected():
    """A constant that happens to equal the answer is not a method."""
    from crosscheck.budget import Budget
    from crosscheck.tools.registry import Toolbox
    from crosscheck.tools.sql import SQLError

    sandbox = SQLSandbox(demo_dataset())
    try:
        assert sandbox.uses_dataset("SELECT 1") is False
        assert sandbox.uses_dataset("SELECT 97653.58 AS net_revenue") is False
        assert sandbox.uses_dataset("SELECT COUNT(*) FROM orders") is True
        with pytest.raises(SQLError, match="does not read"):
            Toolbox(demo_dataset(), sandbox, Budget()).run_sql("SELECT 97653.58 AS net_revenue")
    finally:
        sandbox.close()


def test_a_numeric_column_with_nulls_stays_numeric():
    """A NULL must not turn a numeric column into TEXT (which sorts lexicographically)."""
    from crosscheck.dataset import Dataset

    dataset = Dataset(
        name="nulls",
        tables={"t": [{"id": 1, "x": 10.0}, {"id": 2, "x": None}]},
    )
    sandbox = SQLSandbox(dataset)
    try:
        rows = sandbox.execute("SELECT x FROM t ORDER BY x").rows
        assert rows[0][0] is None
        assert rows[1][0] == 10.0
        kind = sandbox.execute("SELECT typeof(x) FROM t WHERE x IS NOT NULL").rows[0][0]
        assert kind == "real"
    finally:
        sandbox.close()


def test_scale_factor_inside_a_case_branch_is_not_an_answer_literal():
    """Unit-scale factors (percent/cents) inside CASE/IIF branches remain legitimate."""
    from crosscheck.tools.sql import has_constant_case_branch

    assert (
        has_constant_case_branch(
            "SELECT CASE WHEN COUNT(*) > 0 THEN SUM(oi.qty * oi.unit_price) / 100 "
            "ELSE 0 END FROM order_items oi"
        )
        is False
    )
    assert (
        has_constant_case_branch(
            "SELECT IIF(COUNT(*) > 0, SUM(oi.qty * oi.unit_price) * 100, 0) "
            "FROM order_items oi"
        )
        is False
    )
