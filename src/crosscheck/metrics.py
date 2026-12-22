"""Metric packs: what a dataset can answer.

A dataset is not a metric. A pack declares the tables it needs and the metrics it
can verify; the planner picks the pack from the dataset's tables, so an uploaded
dataset with a different shape is routed to the right methods instead of failing
inside a query.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


class UnsupportedDataset(ValueError):
    """The dataset's tables match no metric pack."""


@dataclass(frozen=True)
class MetricPack:
    name: str
    requires: frozenset[str]
    metrics: tuple[str, ...]
    default_metric: str
    description: str

    def supports(self, tables: Iterable[str]) -> bool:
        return self.requires <= set(tables)


WAREHOUSE_PACK = MetricPack(
    name="warehouse",
    requires=frozenset({"orders", "order_items", "refunds"}),
    metrics=("revenue", "order_count", "aov"),
    default_metric="revenue",
    description="Net revenue, order count and average order value from orders/items/refunds.",
)

SAAS_PACK = MetricPack(
    name="saas",
    requires=frozenset({"accounts", "subscriptions"}),
    metrics=("mrr",),
    default_metric="mrr",
    description="Monthly recurring revenue from an account subscription history.",
)

PACKS: tuple[MetricPack, ...] = (WAREHOUSE_PACK, SAAS_PACK)


def pack_for(tables: Iterable[str]) -> MetricPack:
    table_set = set(tables)
    for pack in PACKS:
        if pack.supports(table_set):
            return pack
    expected = "; ".join(f"{p.name} needs {sorted(p.requires)}" for p in PACKS)
    raise UnsupportedDataset(
        f"no metric pack supports tables {sorted(table_set)}. {expected}"
    )
