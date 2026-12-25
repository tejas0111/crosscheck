"""Streaming independent recomputation inside DuckDB.

For the built-in metrics this computes the same canonical row-level result
as `tools/recompute.py` using SQL aggregation over the database connection, so
neither challenge probes nor receipt verification need to materialise the full
dataset into Python memory. Custom declared metrics still use their Python
`independent` row walk.
"""

from __future__ import annotations

from typing import Any

from .metrics import BUILTIN_LABELS

BUILTIN = frozenset(BUILTIN_LABELS)


def _where(filters: dict[str, str], placeholder: str = "?") -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if filters.get("segment"):
        clauses.append(f"o.segment = {placeholder}")
        params.append(filters["segment"])
    if filters.get("start"):
        clauses.append(f"o.created_at >= {placeholder}")
        params.append(filters["start"])
    if filters.get("end"):
        clauses.append(f"o.created_at <= {placeholder}")
        params.append(filters["end"])
    if filters.get("status"):
        clauses.append(f"o.status = {placeholder}")
        params.append(filters["status"])
    if filters.get("region"):
        clauses.append(f"o.region = {placeholder}")
        params.append(filters["region"])
    return (" AND ".join(clauses), params)


def duckdb_recompute_value(
    conn: Any,
    metric: str,
    filters: dict[str, str] | None = None,
    placeholder: str = "?",
) -> float | None:
    """Independent row-level value computed in the database, or None if unsupported.

    `conn` may be a DuckDB connection whose active tables are either `main`
    (baseline) or `temp.main` challenge copies; unqualified table names resolve
    to the active set.
    """
    if metric not in BUILTIN:
        return None
    params: list[Any] = []
    if metric == "mrr":
        clauses = []
        if filters and filters.get("segment"):
            clauses.append(f"a.segment = {placeholder}")
            params.append(filters["segment"])
        if filters and filters.get("region"):
            clauses.append(f"a.region = {placeholder}")
            params.append(filters["region"])
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = (
            "WITH ranked AS ("
            " SELECT s.mrr, ROW_NUMBER() OVER ("
            "   PARTITION BY s.account_id "
            "   ORDER BY s.effective_at DESC, s.subscription_id DESC"
            " ) AS rn FROM subscriptions s "
            f"JOIN accounts a ON a.account_id = s.account_id{where}"
            ") SELECT COALESCE(SUM(mrr), 0.0) FROM ranked WHERE rn = 1"
        )
        return float(conn.execute(sql, params).fetchone()[0] or 0.0)

    where, params = _where(filters or {}, placeholder)
    clause = (" WHERE " + where) if where else ""
    sql = (
        "WITH filtered AS (SELECT order_id FROM orders o" + clause + "), "
        "items AS ("
        " SELECT oi.order_id, SUM(oi.qty * oi.unit_price) AS total, COUNT(*) AS rows "
        " FROM order_items oi JOIN filtered f ON f.order_id = oi.order_id "
        " GROUP BY oi.order_id"
        "), "
        "refunds AS ("
        " SELECT r.order_id, SUM(r.amount) AS total FROM refunds r "
        " JOIN items i ON i.order_id = r.order_id GROUP BY r.order_id"
        ") "
        "SELECT COALESCE(SUM(i.total), 0.0), "
        "COALESCE(SUM(COALESCE(r.total, 0.0)), 0.0), COUNT(*) "
        "FROM items i LEFT JOIN refunds r ON r.order_id = i.order_id"
    )
    items_total, refunds_total, n_orders = conn.execute(sql, params).fetchone()
    if metric == "refund_rate":
        return round(float(refunds_total) / float(items_total) * 100, 2) if items_total else 0.0
    net = float(items_total or 0.0) - float(refunds_total or 0.0)
    if metric == "revenue":
        return round(net, 2)
    if metric == "order_count":
        return float(n_orders)
    return round(net / n_orders, 2) if n_orders else 0.0
