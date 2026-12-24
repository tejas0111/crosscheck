"""Synthetic datasets whose answer is known by construction.

The plan that builds the data also computes what the answer must be, so a test -
or the evaluation in `scripts/evaluate.py` - can compare the protocol's answer
against a truth neither method produced. Not part of the runtime product.
"""

from __future__ import annotations

import random

from .dataset import Dataset

PRICES = (10.0, 25.5, 99.99, 240.0)
SEGMENTS = ("enterprise", "midmarket", "smb")
STATUSES = ("completed", "cancelled", "refunded")
REGIONS = ("NA", "EMEA", "APAC")


def synthetic_warehouse(
    seed: int, n_orders: int = 30
) -> tuple[Dataset, dict[str, float]]:
    """A warehouse plus the revenue, order count and AOV the plan implies."""
    rng = random.Random(seed)
    orders, items, refunds = [], [], []
    revenue = 0.0
    counted = 0
    for i in range(n_orders):
        oid = f"O-{i:04d}"
        orders.append(
            {
                "order_id": oid,
                "segment": rng.choice(SEGMENTS),
                # Spread orders across all four quarters so quarter-filtered
                # evaluations (e.g. the 20-family adversarial suite's Q3 question)
                # have nonzero truth and can distinguish correct from wrong SQL.
                "created_at": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
                "status": rng.choice(STATUSES),
                "region": rng.choice(REGIONS),
            }
        )
        item_total = 0.0
        for _ in range(rng.randint(0, 3)):
            qty = rng.randint(1, 4)
            price = rng.choice(PRICES)
            items.append({"order_id": oid, "qty": qty, "unit_price": price, "product_id": "P"})
            item_total += qty * price
        refund_total = 0.0
        if item_total and rng.random() < 0.5:
            for _ in range(rng.randint(1, 3)):
                amount = round(rng.uniform(5, 60), 2)
                refunds.append({"order_id": oid, "amount": amount, "reason": "damaged"})
                refund_total += amount
        if item_total:
            counted += 1
            revenue += item_total - refund_total
    dataset = Dataset(
        name=f"synthetic-{seed}",
        tables={"orders": orders, "order_items": items, "refunds": refunds},
    )
    return dataset, {
        "revenue": revenue,
        "order_count": float(counted),
        "aov": revenue / counted if counted else 0.0,
    }


def synthetic_saas(seed: int) -> tuple[Dataset, float]:
    """A subscription history plus the MRR the plan implies (latest row per account)."""
    rng = random.Random(seed)
    accounts, subscriptions = [], []
    expected = 0.0
    for i in range(15):
        aid = f"A-{i:03d}"
        accounts.append(
            {"account_id": aid, "segment": rng.choice(["enterprise", "smb"]),
             "region": rng.choice(REGIONS)}
        )
        latest_key = ("", "")
        latest_mrr = 0.0
        for k in range(rng.randint(1, 4)):
            sid = f"S-{i}-{k}"
            effective = f"2026-0{rng.randint(1, 9)}-{rng.randint(1, 28):02d}"
            mrr = round(rng.uniform(10, 500), 2)
            subscriptions.append(
                {"subscription_id": sid, "account_id": aid, "mrr": mrr,
                 "effective_at": effective}
            )
            if (effective, sid) > latest_key:
                latest_key, latest_mrr = (effective, sid), mrr
        expected += latest_mrr
    return (
        Dataset(name=f"saas-{seed}", tables={"accounts": accounts,
                                              "subscriptions": subscriptions}),
        expected,
    )
