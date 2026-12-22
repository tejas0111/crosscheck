"""Independent re-derivation, in plain Python.

This is deliberately *not* SQL. It walks the raw rows, groups them per order and
combines the groups - a different algorithm on a different engine. It also
quantifies what a naive join would have done, so the adjudicator can rule on
evidence instead of vibes.

Three metrics share the same base facts, each with its own classic hazard:

- `revenue`: a fan-out join inflates both the item sum and the refund sum.
- `order_count`: `COUNT(*)` counts joined rows, not orders.
- `aov`: average order value inherits both the inflated numerator and denominator.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ..dataset import Dataset

METRICS = ("revenue", "order_count", "aov")

METRIC_LABELS = {
    "revenue": "net revenue",
    "order_count": "order count",
    "aov": "average order value",
}

METRIC_UNITS = {"revenue": "USD", "order_count": "orders", "aov": "USD"}


def format_value(metric: str, value: float, with_unit: bool = True) -> str:
    """Counts are counts, not dollars."""
    if metric == "order_count":
        text = f"{int(round(value)):,}"
        return f"{text} orders" if with_unit else text
    return f"${value:,.2f}"


def recompute_metric(
    dataset: Dataset,
    metric: str = "revenue",
    segment: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    if metric not in METRICS:
        raise ValueError(f"unknown metric {metric!r}; expected one of {METRICS}")

    orders: dict[str, dict[str, Any]] = {}
    for order in dataset.table("orders"):
        if segment and order.get("segment") != segment:
            continue
        created = str(order.get("created_at", ""))
        if start and created < start:
            continue
        if end and created > end:
            continue
        orders[str(order["order_id"])] = order

    items_by_order: dict[str, float] = defaultdict(float)
    item_rows_by_order: dict[str, int] = defaultdict(int)
    for item in dataset.table("order_items"):
        oid = str(item["order_id"])
        if oid in orders:
            items_by_order[oid] += float(item["qty"]) * float(item["unit_price"])
            item_rows_by_order[oid] += 1

    refunds_by_order: dict[str, float] = defaultdict(float)
    refund_rows_by_order: dict[str, int] = defaultdict(int)
    for refund in dataset.table("refunds"):
        oid = str(refund["order_id"])
        if oid in orders:
            refunds_by_order[oid] += float(refund["amount"])
            refund_rows_by_order[oid] += 1

    # Only orders that actually appear in the item table can be counted by any method.
    counted_orders = [oid for oid in orders if item_rows_by_order.get(oid, 0) > 0]
    n_orders = len(counted_orders)
    items_total = sum(items_by_order.values())
    refunds_total = sum(refunds_by_order.values())
    net = items_total - refunds_total

    # What the naive LEFT JOIN would produce: each item row repeats once per refund of
    # its order, and each refund row repeats once per item of its order.
    naive_item_total = 0.0
    naive_refund_total = 0.0
    naive_rows = 0
    multi_refund_orders = 0
    worst: list[dict[str, Any]] = []
    for oid in orders:
        items = item_rows_by_order.get(oid, 0)
        refunds = refund_rows_by_order.get(oid, 0)
        repeats = max(1, refunds)
        naive_rows += items * repeats
        naive_item_total += items_by_order.get(oid, 0.0) * repeats
        naive_refund_total += refunds_by_order.get(oid, 0.0) * items
        if refunds > 1:
            multi_refund_orders += 1
            worst.append(
                {
                    "order_id": oid,
                    "item_rows": items,
                    "refund_rows": refunds,
                    "item_total": round(items_by_order.get(oid, 0.0), 2),
                    "refund_total": round(refunds_by_order.get(oid, 0.0), 2),
                    "inflated_by": round(items_by_order.get(oid, 0.0) * (repeats - 1), 2),
                }
            )
    worst.sort(key=lambda row: row["inflated_by"], reverse=True)
    naive_net = naive_item_total - naive_refund_total

    if metric == "revenue":
        value = round(net, 2)
        naive_value = round(naive_net, 2)
    elif metric == "order_count":
        value = float(n_orders)
        naive_value = float(naive_rows)
    else:  # aov
        value = round(net / n_orders, 2) if n_orders else 0.0
        naive_value = round(naive_net / naive_rows, 2) if naive_rows else 0.0

    return {
        "method": "recompute",
        "method_detail": "row-level Python aggregation, grouped per order, no joins",
        "metric": metric,
        "value": value,
        "naive_join_value": naive_value,
        "items_total": round(items_total, 2),
        "refunds_total": round(refunds_total, 2),
        "net_total": round(net, 2),
        "orders_matched": n_orders,
        "item_rows": sum(item_rows_by_order.values()),
        "refund_rows": sum(refund_rows_by_order.values()),
        "naive_join_rows": naive_rows,
        "duplicated_rows": naive_rows - sum(item_rows_by_order.values()),
        "orders_with_multiple_refunds": multi_refund_orders,
        "naive_join_net_value": round(naive_net, 2),
        "worst_orders": worst[:3],
    }


def recompute_revenue(
    dataset: Dataset,
    segment: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Backwards-compatible convenience wrapper."""
    return recompute_metric(dataset, "revenue", segment=segment, start=start, end=end)
