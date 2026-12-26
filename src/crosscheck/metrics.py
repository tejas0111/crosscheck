"""Metric packs: what a dataset can answer.

A dataset is not a metric. A pack declares the tables it needs and the metrics it
can verify; the planner picks the pack from the dataset's tables, so an uploaded
dataset with a different shape is routed to the right methods instead of failing
inside a query.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any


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
    metrics=("revenue", "order_count", "aov", "refund_rate"),
    default_metric="revenue",
    description="Net revenue, order count, average order value and refund rate.",
)

SAAS_PACK = MetricPack(
    name="saas",
    requires=frozenset({"accounts", "subscriptions"}),
    metrics=("mrr",),
    default_metric="mrr",
    description="Monthly recurring revenue from an account subscription history.",
)

PACKS: tuple[MetricPack, ...] = (WAREHOUSE_PACK, SAAS_PACK)

BUILTIN_LABELS = {
    "revenue": "Net revenue",
    "order_count": "Order count",
    "aov": "Average order value",
    "refund_rate": "Refund rate",
    "mrr": "MRR",
}
BUILTIN_UNITS = {
    "revenue": "USD",
    "order_count": "orders",
    "aov": "USD",
    "refund_rate": "%",
    "mrr": "USD",
}

# Versioned business definitions sealed into receipts, so an auditor can see
# exactly which semantics were certified rather than guessing from the number.
DEFINITIONS = {
    "revenue": "revenue:booked-all-statuses-v1",
    "order_count": "order_count:booked-orders-v1",
    "aov": "aov:booked-net-per-order-v1",
    "refund_rate": "refund_rate:refunded-over-gross-orders-v1",
    "mrr": "mrr:latest-subscription-row-v1",
}


def definition_for(name: str) -> str:
    if name in DEFINITIONS:
        return DEFINITIONS[name]
    if custom_metric(name) is not None:
        return f"declared:{name}-v1"
    return ""


@dataclass(frozen=True)
class MetricDefinition:
    """A metric declared once: its two methods, its pack and how it is recognised.

    Declaring a metric is the extension point - `register_metric` wires it into the
    planner, the analyst's SQL, the independent recompute and the receipt verifier
    without editing the package.
    """

    name: str
    label: str
    unit: str
    tables: frozenset[str]
    first_pass_sql: Callable[[dict[str, str]], str]
    verified_sql: Callable[[dict[str, str]], str]
    independent: Callable[..., dict[str, Any]]
    keywords: tuple[str, ...] = ()
    summary: Callable[[dict[str, Any]], str] | None = None
    pack_name: str = ""
    requires: frozenset[str] = frozenset()
    statuses: tuple[str, ...] = ()
    filter_table: str = ""
    join_key: str = ""
    numeric_fields: tuple[tuple[str, str], ...] = ()


_CUSTOM: dict[str, MetricDefinition] = {}


def register_metric(definition: MetricDefinition) -> None:
    """Add a metric to the pack that supports its tables."""
    if definition.name in BUILTIN_LABELS or any(
        definition.name in pack.metrics for pack in PACKS
    ):
        raise ValueError(f"metric {definition.name!r} already exists")
    own_pack = definition.pack_name or definition.requires
    if not own_pack and not any(pack.supports(definition.tables) for pack in PACKS):
        raise ValueError(
            f"no pack supports tables {sorted(definition.tables)}; expected one of "
            f"{[sorted(pack.requires) for pack in PACKS]}"
        )
    _CUSTOM[definition.name] = definition
    _rebuild_packs()


def unregister_metric(name: str) -> None:
    _CUSTOM.pop(name, None)
    _rebuild_packs()


def custom_metric(name: str) -> MetricDefinition | None:
    return _CUSTOM.get(name)


def custom_metrics() -> tuple[MetricDefinition, ...]:
    return tuple(_CUSTOM.values())


def _rebuild_packs() -> None:
    global PACKS
    base: list[MetricPack] = [WAREHOUSE_PACK, SAAS_PACK]
    declared: dict[str | frozenset[str], list[MetricDefinition]] = {}
    for definition in _CUSTOM.values():
        if definition.pack_name or definition.requires:
            key = definition.pack_name or definition.requires
            declared.setdefault(key, []).append(definition)
    for group in declared.values():
        first = group[0]
        base.append(
            MetricPack(
                name=first.pack_name or f"declared_{first.name}",
                requires=first.requires or first.tables,
                metrics=tuple(d.name for d in group),
                default_metric=first.name,
                description=f"Declared metric {first.label}.",
            )
        )
    rebuilt: list[MetricPack] = []
    for pack in base:
        added = tuple(
            d.name
            for d in _CUSTOM.values()
            if not (d.pack_name or d.requires) and pack.supports(d.tables)
        )
        rebuilt.append(replace(pack, metrics=pack.metrics + added) if added else pack)
    PACKS = tuple(rebuilt)


def metric_label(name: str) -> str:
    custom = _CUSTOM.get(name)
    if custom is not None:
        return custom.label
    return BUILTIN_LABELS.get(name, name.replace("_", " ").title())


def metric_unit(name: str) -> str:
    custom = _CUSTOM.get(name)
    if custom is not None:
        return custom.unit
    return BUILTIN_UNITS.get(name, "")


def metric_catalog_entry(name: str) -> dict[str, Any]:
    """Describe a metric for prompts and self-serve API responses."""
    definition = custom_metric(name)
    if definition is None:
        return {
            "name": name,
            "label": metric_label(name),
            "unit": metric_unit(name),
            "keywords": [],
            "statuses": [],
            "custom": False,
        }
    example_sql = " ".join(str(definition.first_pass_sql({})).split())
    if len(example_sql) > 600:
        example_sql = example_sql[:597] + "..."
    return {
        "name": definition.name,
        "label": definition.label,
        "unit": definition.unit,
        "keywords": list(definition.keywords),
        "statuses": list(definition.statuses),
        "sql_example": example_sql,
        "custom": True,
    }


def pack_for(tables: Iterable[str]) -> MetricPack:
    table_set = set(tables)
    for pack in PACKS:
        if pack.supports(table_set):
            return pack
    expected = "; ".join(f"{p.name} needs {sorted(p.requires)}" for p in PACKS)
    raise UnsupportedDataset(
        f"no metric pack supports tables {sorted(table_set)}. {expected}. "
        "For custom tables, declare a metric contract in JSON and set "
        "CROSSCHECK_METRIC_CONTRACTS to its path. See docs/METRIC_CONTRACTS.md "
        "and config/metrics.example.json for the tickets example."
    )
