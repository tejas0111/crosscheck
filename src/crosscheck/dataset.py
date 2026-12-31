"""Datasets: deterministic demo data and local warehouse loading.

The demo dataset is generated with a fixed seed so every number in the demo and the
tests is reproducible. It is shaped like an ordinary e-commerce warehouse
(orders, order_items, refunds) - including the classic many-to-one join hazard that
makes a naive revenue query overcount.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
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
    def load_sqlite(cls, path: Path, name: str | None = None) -> Dataset:
        """Read every table out of a SQLite database, opened read-only."""
        if not path.is_file():
            raise FileNotFoundError(f"no SQLite database at {path}")
        conn = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA temp_store=MEMORY")
            tables = [
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
            ]
            rows: dict[str, list[dict[str, Any]]] = {}
            columns: dict[str, list[str]] = {}
            for table in tables:
                quoted = table.replace('"', '""')
                cursor = conn.execute(f'SELECT * FROM "{quoted}"')
                columns[table] = [d[0] for d in cursor.description]
                rows[table] = [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()
        return cls(name=name or path.stem, tables=rows, columns=columns)

    @classmethod
    def load_duckdb(cls, path: Path, name: str | None = None) -> Dataset:
        """Read every table out of a DuckDB database, opened read-only.

        Needs the optional `duckdb` dependency.
        """
        try:
            import duckdb
        except ImportError as exc:  # pragma: no cover - depends on the install
            raise RuntimeError("reading DuckDB needs the 'duckdb' dependency") from exc
        if not path.is_file():
            raise FileNotFoundError(f"no DuckDB database at {path}")
        conn = duckdb.connect(str(path), read_only=True)
        try:
            tables = [
                row[0]
                for row in conn.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'main' ORDER BY table_name"
                ).fetchall()
            ]
            rows: dict[str, list[dict[str, Any]]] = {}
            columns: dict[str, list[str]] = {}
            for table in tables:
                quoted = table.replace('"', '""')
                cursor = conn.execute(f'SELECT * FROM "{quoted}"')
                columns[table] = [d[0] for d in cursor.description]
                rows[table] = [
                    dict(zip(columns[table], row, strict=True)) for row in cursor.fetchall()
                ]
        finally:
            conn.close()
        return cls(name=name or path.stem, tables=rows, columns=columns)

    @classmethod
    def load_parquet(cls, path: Path, name: str | None = None) -> Dataset:
        """Read a single Parquet file as one named table."""
        try:
            import duckdb
        except ImportError as exc:  # pragma: no cover - depends on the install
            raise RuntimeError("reading Parquet needs the 'duckdb' dependency") from exc
        if not path.is_file():
            raise FileNotFoundError(f"no Parquet file at {path}")
        try:
            with duckdb.connect() as conn:
                cursor = conn.execute("SELECT * FROM read_parquet(?)", [str(path)])
                columns = [d[0] for d in cursor.description]
                rows = [
                    dict(zip(columns, map(_parquet_value, row), strict=True))
                    for row in cursor.fetchall()
                ]
        except duckdb.Error as exc:
            raise ValueError(f"cannot read Parquet file {path}: {exc}") from exc
        if not rows:
            raise ValueError(f"Parquet file {path} has no rows")
        table = name or path.stem
        return cls(name=table, tables={table: rows}, columns={table: columns})

    @classmethod
    def load_parquet_dir(cls, directory: Path, name: str | None = None) -> Dataset:
        """Read one table per Parquet file, using file stems as table names."""
        tables: dict[str, list[dict[str, Any]]] = {}
        columns: dict[str, list[str]] = {}
        for path in sorted(_parquet_files(directory)):
            if path.stem in tables:
                raise ValueError(f"duplicate Parquet table {path.stem!r} in {directory}")
            dataset = cls.load_parquet(path)
            tables.update(dataset.tables)
            columns.update(dataset.columns)
        if not tables:
            raise FileNotFoundError(f"no Parquet files in {directory}")
        return cls(name=name or directory.name, tables=tables, columns=columns)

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


SQLITE_SUFFIXES = {".db", ".sqlite", ".sqlite3"}
DUCKDB_SUFFIXES = {".duckdb", ".ddb"}
PARQUET_SUFFIXES = {".parquet", ".pq"}


def _parquet_value(value: Any) -> Any:
    if isinstance(value, date):  # includes datetime
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return str(value)
    return value


def _parquet_files(directory: Path) -> list[Path]:
    return [p for p in directory.iterdir() if p.suffix.lower() in PARQUET_SUFFIXES and p.is_file()]


def _dataset_from_package() -> Dataset | None:
    """Try to load the demo dataset from the crosscheck package resources.

    Works both from the repo source (data/ at CWD) and from an installed wheel
    where data files are inside the wheel under crosscheck/data/.
    Returns None if neither location is available.
    """
    import crosscheck
    # Check multiple possible locations
    candidates = [
        # Installed wheel: .../site-packages/crosscheck/data/demo/
        Path(crosscheck.__path__[0]) / "data" / "demo",
        # Repo source (editable): .../src/crosscheck/../data/demo
        Path(crosscheck.__path__[0]).parent.parent / "data" / "demo",
    ]
    for pkg_data in candidates:
        if pkg_data.is_dir():
            # Verify it has CSV files or parquet files
            has_csv = any(pkg_data.glob("*.csv"))
            has_parquet = any(_parquet_files(pkg_data))
            if has_csv or has_parquet:
                return load_dataset(pkg_data)
    return None


def load_dataset_or_demo(path: Path | None = None) -> Dataset:
    """Use the demo only when no local dataset is present.

    When *path* is None (no --dataset CLI arg), fall back to the package data
    directory if the CWD path is not found, so the function works both from the
    repo source and from an installed wheel.

    When *path* is given (explicit --dataset CLI arg):
      - If the exact path is Path("data/demo") and it does not exist at CWD,
        fall back to the packaged crosscheck/data/demo (wheel/non-repo mode).
      - For any other explicit path that does not exist, raise FileNotFoundError
        (strict behavior, no silent fallback).
    """
    if path is None:
        # No explicit --dataset: try package fallback then generated demo
        pkg_data = _dataset_from_package()
        if pkg_data is not None:
            return pkg_data
        return demo_dataset()

    # Explicit --dataset path was provided
    if path == Path("data/demo"):
        # Special case: default data/demo missing from CWD → fall back to package
        pkg_data = _dataset_from_package()
        if pkg_data is not None:
            return pkg_data
        # Package also missing → raise error (no demo data available)
        raise FileNotFoundError(f"no dataset at {path}")
    # Arbitrary explicit path: strict error if missing
    return load_dataset(path)


def load_dataset(path: Path, name: str | None = None) -> Dataset:
    """Load CSV, Parquet, SQLite or DuckDB data. CSV wins in mixed directories."""
    if path.is_dir():
        if not any(path.glob("*.csv")) and _parquet_files(path):
            return Dataset.load_parquet_dir(path, name=name)
        return Dataset.load_csvs(path, name=name)
    if not path.is_file():
        raise FileNotFoundError(f"no dataset at {path}")
    if path.suffix.lower() in SQLITE_SUFFIXES:
        return Dataset.load_sqlite(path, name=name)
    if path.suffix.lower() in DUCKDB_SUFFIXES:
        return Dataset.load_duckdb(path, name=name)
    if path.suffix.lower() in PARQUET_SUFFIXES:
        return Dataset.load_parquet(path, name=name)
    return Dataset.load_csvs(path.parent, name=name or path.stem)


def _coerce(row: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, raw in row.items():
        if isinstance(raw, str) and len(raw) > 1 and raw.startswith("0") and raw.isdigit():
            out[key] = raw  # an identifier like 007, not the number 7
            continue
        try:
            out[key] = int(raw)
        except (TypeError, ValueError):
            try:
                number = float(raw)
            except (TypeError, ValueError):
                out[key] = raw
            else:
                # "nan"/"inf" parse as floats but are not valid measurements;
                # keep them as text so the upload validators reject them loudly.
                out[key] = number if math.isfinite(number) else raw
    return out


def demo_saas_dataset(seed: int = 23, n_accounts: int = 140) -> Dataset:
    """A subscription business: accounts, a subscription *history*, and users.

    The hazard is temporal: subscriptions is an append-only history with several
    active-looking rows per account, so a plain SUM over it overstates MRR. The
    independent method takes the latest row per account.
    """
    rng = random.Random(seed)
    plans = [("starter", 49.0), ("growth", 199.0), ("scale", 799.0), ("enterprise", 2400.0)]
    accounts: list[dict[str, Any]] = []
    subscriptions: list[dict[str, Any]] = []
    users: list[dict[str, Any]] = []
    start = date(2024, 1, 1)
    sub_no = 0
    user_no = 0

    for i in range(n_accounts):
        aid = f"A-{1000 + i}"
        segment = rng.choices(SEGMENTS, weights=[0.30, 0.40, 0.30])[0]
        accounts.append(
            {
                "account_id": aid,
                "name": f"Account {i:03d}",
                "segment": segment,
                "region": rng.choice(REGIONS),
                "started_at": (start + timedelta(days=rng.randrange(600))).isoformat(),
            }
        )
        for _ in range(rng.randint(1, 4)):
            user_no += 1
            users.append(
                {
                    "user_id": f"U-{user_no:04d}",
                    "account_id": aid,
                    "role": rng.choice(["admin", "member", "billing"]),
                    "created_at": (start + timedelta(days=rng.randrange(600))).isoformat(),
                }
            )
        _, base_plan = rng.choice(plans)
        base = base_plan * rng.uniform(0.8, 1.3)
        rows = rng.choices([1, 2, 3, 4], weights=[0.34, 0.30, 0.21, 0.15])[0]
        day = rng.randrange(0, 500)
        for k in range(rows):
            sub_no += 1
            day += rng.randrange(20, 220)
            mrr = round(base * (1 + 0.15 * k) * rng.uniform(0.95, 1.05), 2)
            subscriptions.append(
                {
                    "subscription_id": f"S-{sub_no:05d}",
                    "account_id": aid,
                    "mrr": mrr,
                    "status": "active",
                    "effective_at": (start + timedelta(days=min(day, 900))).isoformat(),
                }
            )

    return Dataset(
        name=f"saas-demo-{seed}",
        tables={"accounts": accounts, "subscriptions": subscriptions, "users": users},
    )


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
