"""Datasets: deterministic demo data and CSV loading.

The demo dataset is generated with a fixed seed so every number in the demo and the
tests is reproducible. It is shaped like an ordinary e-commerce warehouse
(orders, order_items, refunds) - including the classic many-to-one join hazard that
makes a naive revenue query overcount.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REGIONS = ["NA", "EMEA", "APAC"]
SEGMENTS = ["enterprise", "midmarket", "smb"]
PRODUCTS = [
    ("PRO-01", 49.0),
    ("PRO-02", 120.0),
    ("PRO-03", 240.0),
    ("PRO-04", 15.0),
    ("PRO-05", 890.0),
    ("PRO-06", 75.0),
]
REFUND_REASONS = ["damaged", "duplicate", "late delivery", "not as described", "goodwill"]


@dataclass(frozen=True)
class Dataset:
    name: str
    tables: dict[str, list[dict[str, Any]]]
    columns: dict[str, list[str]] = field(default_factory=dict)

    def columns_for(self, table: str) -> list[str]:
        if table in self.columns:
            return self.columns[table]
        rows = self.tables.get(table) or []
        return list(rows[0].keys()) if rows else []

    def sha256(self) -> str:
        body = json.dumps(self.tables, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(body.encode("utf-8")).hexdigest()

    def table(self, name: str) -> list[dict[str, Any]]:
        return self.tables[name]

    @property
    def table_names(self) -> list[str]:
        return sorted(self.tables)

    def write_csvs(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        for name, rows in self.tables.items():
            path = directory / f"{name}.csv"
            with path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=self.columns_for(name))
                writer.writeheader()
                writer.writerows(rows)

    @classmethod
    def load_csvs(cls, directory: Path, name: str | None = None) -> Dataset:
        tables: dict[str, list[dict[str, Any]]] = {}
        columns: dict[str, list[str]] = {}
        for path in sorted(directory.glob("*.csv")):
            with path.open(newline="", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                columns[path.stem] = list(reader.fieldnames or [])
                tables[path.stem] = [_coerce(row) for row in reader]
        if not tables:
            raise FileNotFoundError(f"no CSV files in {directory}")
        return cls(name=name or directory.name, tables=tables, columns=columns)


def _coerce(row: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, raw in row.items():
        try:
            out[key] = int(raw)
        except (TypeError, ValueError):
            try:
                out[key] = float(raw)
            except (TypeError, ValueError):
                out[key] = raw
    return out


def demo_dataset(seed: int = 54, n_orders: int = 620) -> Dataset:
    """Generate the deterministic demo warehouse.

    Deliberately realistic: some orders have two refunds, which is what makes a
    refund join fan out the item rows.
    """
    rng = random.Random(seed)
    orders: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    refunds: list[dict[str, Any]] = []
    start = date(2026, 1, 1)
    item_no = 0
    refund_no = 0

    for i in range(n_orders):
        oid = f"O-{1000 + i}"
        day = start + timedelta(days=rng.randrange(365))
        segment = rng.choices(SEGMENTS, weights=[0.32, 0.38, 0.30])[0]
        region = rng.choice(REGIONS)
        status = rng.choices(["completed", "cancelled", "refunded"], weights=[0.84, 0.06, 0.10])[0]
        orders.append(
            {
                "order_id": oid,
                "customer_id": f"C-{rng.randrange(120):03d}",
                "region": region,
                "segment": segment,
                "status": status,
                "created_at": day.isoformat(),
                "channel": rng.choice(["web", "partner", "sales"]),
            }
        )
        for _ in range(rng.randint(1, 4)):
            item_no += 1
            product, price = rng.choice(PRODUCTS)
            items.append(
                {
                    "item_id": f"I-{item_no:05d}",
                    "order_id": oid,
                    "product_id": product,
                    "qty": rng.randint(1, 5),
                    "unit_price": price,
                }
            )
        if status == "refunded" or rng.random() < 0.08:
            for _ in range(rng.choices([1, 2, 3], weights=[0.55, 0.33, 0.12])[0]):
                refund_no += 1
                refunds.append(
                    {
                        "refund_id": f"R-{refund_no:04d}",
                        "order_id": oid,
                        "amount": round(rng.uniform(20, 420), 2),
                        "reason": rng.choice(REFUND_REASONS),
                        "status": "processed",
                    }
                )

    return Dataset(
        name=f"demo-warehouse-{seed}",
        tables={"orders": orders, "order_items": items, "refunds": refunds},
    )
