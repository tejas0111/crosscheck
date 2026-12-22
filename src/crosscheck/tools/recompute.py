"""Independent re-derivation.

This is deliberately *not* SQL. It walks the raw rows, groups them per order in
plain Python and combines the groups. A different algorithm, a different engine,
the same question - which is exactly what makes a disagreement meaningful.

It also quantifies what a naive join would have done, so the adjudicator can rule
on evidence instead of vibes.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ..dataset import Dataset


def recompute_revenue(
    dataset: Dataset,
    segment: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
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

    items_total = sum(items_by_order.values())
    refunds_total = sum(refunds_by_order.values())
    value = round(items_total - refunds_total, 2)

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

    return {
        "method": "recompute",
        "method_detail": "row-level Python aggregation, grouped per order, no joins",
        "value": value,
        "items_total": round(items_total, 2),
        "refunds_total": round(refunds_total, 2),
        "orders_matched": len(orders),
        "item_rows": sum(item_rows_by_order.values()),
        "refund_rows": sum(refund_rows_by_order.values()),
        "naive_join_rows": naive_rows,
        "duplicated_rows": naive_rows - sum(item_rows_by_order.values()),
        "orders_with_multiple_refunds": multi_refund_orders,
        "naive_join_net_value": round(naive_item_total - naive_refund_total, 2),
        "worst_orders": worst[:3],
    }
