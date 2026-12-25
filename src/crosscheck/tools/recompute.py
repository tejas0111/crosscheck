"""Independent re-derivation, in plain Python.

This is deliberately *not* SQL. It walks the raw rows, groups them per order and
combines the groups - a different algorithm on a different engine. It also
quantifies what a naive join would have done, so the adjudicator can rule on
evidence instead of vibes.

Four metrics share the same base facts, each with its own classic hazard:

- `revenue`: a fan-out join inflates both the item sum and the refund sum.
- `order_count`: `COUNT(*)` counts joined rows, not orders.
- `aov`: average order value inherits both the inflated numerator and denominator.
- `refund_rate`: fan-out inflates refunds and gross by different factors.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ..dataset import Dataset
from ..metrics import BUILTIN_LABELS, BUILTIN_UNITS, WAREHOUSE_PACK, custom_metric, metric_unit

METRICS = tuple(BUILTIN_LABELS)
METRIC_LABELS = BUILTIN_LABELS
METRIC_UNITS = BUILTIN_UNITS


def format_value(metric: str, value: float, with_unit: bool = True) -> str:
    """Counts are counts, not dollars; a declared metric brings its own unit."""
    if metric == "refund_rate":
        return f"{value:,.2f}%" if with_unit else f"{value:,.2f}"
    if metric == "order_count":
        text = f"{int(round(value)):,}"
        return f"{text} orders" if with_unit else text
    if custom_metric(metric) is not None:
        text = f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
        unit = metric_unit(metric)
        return f"{text} {unit}".rstrip() if with_unit else text
    return f"${value:,.2f}"


def recompute_metric(
    dataset: Dataset,
    metric: str = "revenue",
    segment: str | None = None,
    start: str | None = None,
    end: str | None = None,
    status: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    custom = custom_metric(metric)
    if custom is not None:
        return custom.independent(
            dataset,
            segment=segment,
            start=start,
            end=end,
            status=status,
            region=region,
        )
    if metric == "mrr":
        # MRR is point-in-time: period filters are refused by the planner, so
        # start/end/status are not forwarded to a method that would ignore them.
        return recompute_mrr(dataset, segment=segment, region=region)
    if metric not in WAREHOUSE_PACK.metrics:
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
        if status and order.get("status") != status:
            continue
        if region and order.get("region") != region:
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
    refunds_without_items = 0
    for refund in dataset.table("refunds"):
        oid = str(refund["order_id"])
        if oid not in orders:
            continue
        if item_rows_by_order.get(oid, 0) == 0:
            # An order is a row with items. A refund on a phantom order cannot be
            # netted by either method, so both ignore it and the evidence says so.
            refunds_without_items += 1
            continue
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
    elif metric == "refund_rate":
        value = round(refunds_total / items_total * 100, 2) if items_total else 0.0
        naive_value = (
            round(naive_refund_total / naive_item_total * 100, 2) if naive_item_total else 0.0
        )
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
        "refunds_without_items": refunds_without_items,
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


def recompute_mrr(
    dataset: Dataset,
    segment: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    """Latest subscription row per account, in plain Python.

    Subscriptions is an append-only history: an account can have several
    active-looking rows. MRR is point-in-time, so only the newest row counts. The
    naive query sums them all, and this method quantifies that difference.
    """
    accounts: dict[str, dict[str, Any]] = {}
    for account in dataset.table("accounts"):
        if segment and account.get("segment") != segment:
            continue
        if region and account.get("region") != region:
            continue
        accounts[str(account["account_id"])] = account

    latest: dict[str, dict[str, Any]] = {}
    rows_by_account: dict[str, int] = defaultdict(int)
    for subscription in dataset.table("subscriptions"):
        aid = str(subscription["account_id"])
        if aid not in accounts:
            continue
        rows_by_account[aid] += 1
        current = latest.get(aid)
        key = (
            str(subscription.get("effective_at", "")),
            str(subscription.get("subscription_id", "")),
        )
        if current is None or key > (
            str(current.get("effective_at", "")),
            str(current.get("subscription_id", "")),
        ):
            latest[aid] = subscription

    all_rows_total = round(
        sum(
            float(s["mrr"])
            for s in dataset.table("subscriptions")
            if str(s["account_id"]) in accounts
        ),
        2,
    )
    value = round(sum(float(s["mrr"]) for s in latest.values()), 2)
    multi = [aid for aid, count in rows_by_account.items() if count > 1]
    all_rows_by_account: dict[str, float] = defaultdict(float)
    for subscription in dataset.table("subscriptions"):
        aid = str(subscription["account_id"])
        if aid in accounts:
            all_rows_by_account[aid] += float(subscription["mrr"])
    ranked: list[tuple[float, float, str, int]] = [
        (
            round(all_rows_by_account[aid], 2),
            round(float(latest[aid]["mrr"]), 2),
            aid,
            rows_by_account[aid],
        )
        for aid in multi
    ]
    ranked.sort(reverse=True)
    worst = [
        {"account_id": aid, "rows": rows, "latest_mrr": latest_mrr, "all_rows_mrr": all_mrr}
        for all_mrr, latest_mrr, aid, rows in ranked[:3]
    ]

    return {
        "method": "recompute",
        "method_detail": "latest subscription per account, grouped in Python, no joins",
        "metric": "mrr",
        "value": value,
        "naive_join_value": all_rows_total,
        "latest_total": value,
        "all_rows_total": all_rows_total,
        "accounts_matched": len(latest),
        "subscription_rows": sum(rows_by_account.values()),
        "accounts_with_multiple_rows": len(multi),
        "worst_accounts": worst,
    }
