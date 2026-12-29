"""Dataset registry: the shipped seed warehouse plus validated user uploads.

A dataset is a directory of CSVs. Uploads are untrusted, so they are checked before
they are stored: a name allowlist, a size cap, a row cap, the required tables and
columns, and numeric columns that actually parse. Errors say which file, which
column and what to do - a 422 a person can act on.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import shutil
import tempfile
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from .dataset import PARQUET_SUFFIXES, Dataset, _coerce, _parquet_value, load_dataset

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_ROWS_PER_TABLE = 100_000
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,40}$")

REQUIRED: dict[str, list[str]] = {
    "orders": ["order_id", "segment", "created_at"],
    "order_items": ["order_id", "qty", "unit_price"],
    "refunds": ["order_id", "amount"],
}
NUMERIC: dict[str, list[str]] = {
    "order_items": ["qty", "unit_price"],
    "refunds": ["amount"],
}
DATE_COLUMNS = {"orders": ["created_at"]}

# The SaaS shape the second metric pack verifies.
SAAS_REQUIRED: dict[str, list[str]] = {
    "accounts": ["account_id", "segment"],
    "subscriptions": ["subscription_id", "account_id", "mrr", "effective_at"],
}
SAAS_NUMERIC: dict[str, list[str]] = {"subscriptions": ["mrr"]}

# A duplicated key makes the joined SQL and the row-level walk disagree.
UNIQUE_IDS: dict[str, str] = {
    "orders": "order_id",
    "order_items": "item_id",
    "accounts": "account_id",
    "subscriptions": "subscription_id",
}
SAAS_DATE_COLUMNS: dict[str, list[str]] = {"subscriptions": ["effective_at"]}


class DatasetError(ValueError):
    """An uploaded dataset is invalid. The message is for the user."""


@dataclass(frozen=True)
class DatasetInfo:
    name: str
    sha256: str
    tables: dict[str, int]
    source: str
    created_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "sha256": self.sha256,
            "tables": self.tables,
            "source": self.source,
            "created_at": self.created_at,
        }


def validate_name(name: str) -> str:
    if not NAME_RE.match(name or ""):
        raise DatasetError(
            "name must be 2-41 characters: lowercase letters, numbers, '-' or '_', "
            "starting with a letter or number"
        )
    if name == "demo":
        raise DatasetError("'demo' is reserved for the shipped dataset")
    return name


def _validate_tables(
    dataset: Dataset,
    required: dict[str, list[str]],
    numeric: dict[str, list[str]],
    dates: dict[str, list[str]],
) -> None:
    for table, columns in required.items():
        if table not in dataset.tables:
            raise DatasetError(f"missing {table}.csv")
        declared = dataset.columns_for(table)
        for column in columns:
            if column not in declared:
                raise DatasetError(f"{table}.csv is missing the column '{column}'")
    for table, columns in numeric.items():
        for column in columns:
            for index, row in enumerate(dataset.tables[table]):
                value = row.get(column)
                try:
                    if value is None or (isinstance(value, str) and not value.strip()):
                        raise ValueError("missing")
                    number = float(value)
                    if not math.isfinite(number):
                        raise ValueError("non-finite")
                except (TypeError, ValueError):
                    raise DatasetError(
                        f"{table}.csv row {index + 2}: '{column}' must be a finite number, "
                        f"got {value!r}"
                    ) from None
    for table, columns in dates.items():
        for column in columns:
            for index, row in enumerate(dataset.tables[table]):
                value = str(row.get(column, ""))
                try:
                    datetime.strptime(value, "%Y-%m-%d")
                except ValueError:
                    raise DatasetError(
                        f"{table}.csv row {index + 2}: '{column}' must be YYYY-MM-DD, "
                        f"got {value!r}"
                    ) from None


def _validate_unique(dataset: Dataset) -> None:
    from collections import Counter

    for table, column in UNIQUE_IDS.items():
        rows = dataset.tables.get(table)
        if not rows:
            continue
        counts = Counter(str(row.get(column)) for row in rows)
        duplicates = sorted(value for value, count in counts.items() if count > 1)
        if duplicates:
            raise DatasetError(
                f"{table}.csv has duplicate {column} values (e.g. {duplicates[0]!r}); "
                "every row must be identifiable"
            )


_COLUMN_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_FILTER_COLUMNS = ("segment", "created_at")


def validate_custom_dataset(dataset: Dataset) -> None:
    """Validate an arbitrary CSV schema supported by a declared metric contract."""
    from collections import Counter

    from .metrics import custom_metrics

    if not dataset.tables:
        raise DatasetError("upload has no CSV tables")
    for table, rows in dataset.tables.items():
        if not NAME_RE.match(table):
            raise DatasetError(f"unsafe table name {table!r}")
        columns = dataset.columns_for(table)
        if not columns or not rows:
            raise DatasetError(f"{table}.csv has no rows or columns")
        for column in columns:
            if not _COLUMN_ID.match(column):
                raise DatasetError(f"{table}.csv has an unsafe column name {column!r}")
        # Only the table's own primary key must be unique; repeated foreign keys
        # in child tables are normal (many events per ticket).
        primary = table.rstrip("s") + "_id"
        for column in ("id", primary):
            if column not in columns:
                continue
            counts = Counter(str(row.get(column)) for row in rows)
            duplicates = sorted(value for value, n in counts.items() if n > 1)
            if duplicates:
                raise DatasetError(
                    f"{table}.csv has duplicate {column} values "
                    f"(e.g. {duplicates[0]!r}); every row must be identifiable"
                )
    table_set = set(dataset.tables)
    problems: list[str] = []
    for definition in custom_metrics():
        if not set(definition.requires) <= table_set:
            continue
        parent = definition.filter_table
        if not parent or parent not in table_set:
            continue
        parent_cols = set(dataset.columns_for(parent))
        missing = [c for c in _FILTER_COLUMNS if c not in parent_cols]
        if missing:
            problems.append(
                f"{definition.name}: {parent}.csv requires columns {', '.join(missing)}"
            )
            continue
        if definition.join_key:
            missing_join = [
                table
                for table in sorted(definition.requires)
                if definition.join_key not in dataset.columns_for(table)
            ]
            if missing_join:
                problems.append(
                    f"{definition.name}: table(s) {', '.join(missing_join)} require "
                    f"join column {definition.join_key!r}"
                )
                continue
        invalid = None
        for table, field in definition.numeric_fields:
            if field not in dataset.columns_for(table):
                invalid = f"{table}.csv is missing numeric column {field!r}"
                break
            for row in dataset.table(table):
                val = row.get(field)
                if (
                    not isinstance(val, (int, float, str))
                    or isinstance(val, bool)
                    or (isinstance(val, str) and not val.strip())
                ):
                    invalid = f"{table}.{field} must be numeric (got {val!r})"
                    break
                try:
                    number = float(val)
                except ValueError:
                    invalid = f"{table}.{field} must be numeric (got {val!r})"
                    break
                if not math.isfinite(number):
                    invalid = f"{table}.{field} must be finite (got {val!r})"
                    break
            if invalid:
                break
        if invalid:
            problems.append(f"{definition.name}: {invalid}")
            continue
        bad_date = None
        for row in dataset.table(parent):
            raw = row.get("created_at")
            try:
                date.fromisoformat(str(raw)[:10])
            except ValueError:
                bad_date = raw
                break
        if bad_date is not None:
            problems.append(
                f"{definition.name}: {parent}.created_at must use ISO dates "
                f"(got {bad_date!r})"
            )
            continue
        return
    if problems:
        raise DatasetError("; ".join(problems))
    raise DatasetError(
        "no metric contract supports these tables; declare one with "
        "CROSSCHECK_METRIC_CONTRACTS (see docs/METRIC_CONTRACTS.md)"
    )


def validate_dataset(dataset: Dataset) -> None:
    """Accept a verified shape - warehouse, SaaS, or a declared contract schema."""
    tables = set(dataset.tables)
    if tables & set(SAAS_REQUIRED) and not tables & set(REQUIRED):
        _validate_tables(dataset, SAAS_REQUIRED, SAAS_NUMERIC, SAAS_DATE_COLUMNS)
        _validate_unique(dataset)
        if not dataset.tables["accounts"]:
            raise DatasetError("accounts.csv has no rows")
        if not dataset.tables["subscriptions"]:
            raise DatasetError("subscriptions.csv has no rows")
        return
    if tables & set(REQUIRED):
        _validate_tables(dataset, REQUIRED, NUMERIC, DATE_COLUMNS)
        _validate_unique(dataset)
        if not dataset.tables["orders"]:
            raise DatasetError("orders.csv has no rows")
        if not dataset.tables["order_items"]:
            raise DatasetError("order_items.csv has no rows")
        return
    validate_custom_dataset(dataset)


def _parse_csv(raw: bytes, table: str) -> tuple[list[str], list[dict[str, Any]]]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise DatasetError(f"{table}.csv must be UTF-8") from None
    reader = csv.DictReader(io.StringIO(text))
    columns = [str(c).strip() for c in (reader.fieldnames or []) if c]
    rows: list[dict[str, Any]] = []
    for row in reader:
        if len(rows) >= MAX_ROWS_PER_TABLE:
            raise DatasetError(f"{table}.csv has more than {MAX_ROWS_PER_TABLE:,} rows")
        clean = {str(k).strip(): v for k, v in row.items() if k and not str(k).startswith("None")}
        rows.append(_coerce(clean))
    return columns, rows


def _parse_parquet(raw: bytes, filename: str) -> tuple[list[str], list[dict[str, Any]]]:
    try:
        import duckdb
    except ImportError as exc:
        raise DatasetError("Parquet uploads need the optional duckdb dependency") from exc

    with tempfile.NamedTemporaryFile(suffix=".parquet") as upload:
        upload.write(raw)
        upload.flush()
        try:
            with duckdb.connect() as conn:
                # Bound the decoded row count even for highly compressed uploads.
                cursor = conn.execute(
                    "SELECT * FROM read_parquet(?) LIMIT ?", [upload.name, MAX_ROWS_PER_TABLE + 1]
                )
                columns = [d[0] for d in cursor.description]
                rows = [
                    dict(zip(columns, map(_parquet_value, row), strict=True))
                    for row in cursor.fetchall()
                ]
        except duckdb.Error as exc:
            raise DatasetError(f"cannot read Parquet file {filename}: invalid data") from exc
    if len(rows) > MAX_ROWS_PER_TABLE:
        raise DatasetError(f"{filename} has more than {MAX_ROWS_PER_TABLE:,} rows")
    return columns, rows


class Warehouse:
    def __init__(self, seed_dir: Path, runtime_dir: Path, seed_name: str = "demo") -> None:
        self.seed_dir = seed_dir
        self.runtime_dir = runtime_dir
        self.seed_name = seed_name
        # Parsing the CSVs costs ~10 ms; a run should not pay it every time.
        # Seeds never change; runtime datasets are dropped on save and delete.
        self._cache: dict[str, Dataset] = {}

    # -- lookup ----------------------------------------------------------------
    def _runtime_path(self, name: str) -> Path:
        return self.runtime_dir / name

    def _checked_runtime_path(self, name: str) -> Path:
        """A runtime dataset path that provably stays inside the runtime directory."""
        if not NAME_RE.match(name or ""):
            raise DatasetError(f"invalid dataset name {name!r}")
        path = self._runtime_path(name)
        if path.is_symlink():
            raise DatasetError(f"dataset {name!r} is a symlink; refusing to follow it")
        if path.resolve().parent != self.runtime_dir.resolve():
            raise DatasetError(f"dataset {name!r} escapes the dataset directory")
        return path

    def _seed_dirs(self) -> dict[str, Path]:
        """The primary seed plus sibling CSV directories or SQLite databases."""
        seeds: dict[str, Path] = {}
        is_csv_dir = self.seed_dir.is_dir() and any(self.seed_dir.glob("*.csv"))
        if self.seed_dir.is_file() or is_csv_dir:
            seeds[self.seed_name] = self.seed_dir
        parent = self.seed_dir.parent
        if parent.is_dir():
            for path in sorted(parent.iterdir()):
                if path == self.seed_dir or path.name in seeds:
                    continue
                if path.is_dir() and any(path.glob("*.csv")):
                    seeds[path.name] = path
                elif path.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".duckdb", ".ddb"}:
                    seeds[path.stem] = path
        return seeds

    def exists(self, name: str) -> bool:
        if name in self._seed_dirs():
            return True
        try:
            path = self._checked_runtime_path(name)
        except DatasetError:
            return False
        return (path / "meta.json").exists()

    def get(self, name: str) -> Dataset:
        if name in self._cache:
            return self._cache[name]
        seeds = self._seed_dirs()
        if name in seeds:
            dataset = load_dataset(seeds[name], name=name)
        else:
            path = self._checked_runtime_path(name)
            if not (path / "meta.json").exists():
                raise DatasetError(f"unknown dataset {name!r}")
            dataset = Dataset.load_csvs(path, name=name)
        self._cache[name] = dataset
        return dataset

    def default(self) -> Dataset:
        if self.exists(self.seed_name):
            return self.get(self.seed_name)
        from .dataset import demo_dataset

        return demo_dataset()

    def list(self) -> list[DatasetInfo]:
        infos: list[DatasetInfo] = []
        for seed_name in self._seed_dirs():
            dataset = self.get(seed_name)
            infos.append(
                DatasetInfo(
                    name=seed_name,
                    sha256=dataset.sha256(),
                    tables={k: len(v) for k, v in dataset.tables.items()},
                    source="seed",
                )
            )
        if self.runtime_dir.is_dir():
            for path in sorted(self.runtime_dir.iterdir()):
                meta_file = path / "meta.json"
                if not meta_file.exists():
                    continue
                meta = json.loads(meta_file.read_text())
                infos.append(
                    DatasetInfo(
                        name=meta["name"],
                        sha256=meta["sha256"],
                        tables=meta.get("tables", {}),
                        source="upload",
                        created_at=meta.get("created_at"),
                    )
                )
        return infos

    # -- writes ----------------------------------------------------------------
    def save_upload(self, name: str, files: dict[str, bytes]) -> DatasetInfo:
        validate_name(name)
        total = sum(len(content) for content in files.values())
        if total > MAX_UPLOAD_BYTES:
            raise DatasetError(f"upload is {total:,} bytes; the limit is {MAX_UPLOAD_BYTES:,}")
        if not files:
            raise DatasetError("no CSV or Parquet files uploaded")
        tables: dict[str, list[dict[str, Any]]] = {}
        columns: dict[str, list[str]] = {}
        for filename, content in files.items():
            path = Path(filename)
            table = path.stem
            if not table:
                raise DatasetError(f"invalid filename {filename!r}")
            suffix = path.suffix.lower()
            if suffix != ".csv" and suffix not in PARQUET_SUFFIXES:
                raise DatasetError(f"{path.name}: only .csv, .parquet or .pq files are supported")
            if table in tables:
                raise DatasetError(f"duplicate table {table!r}; upload one file per table")
            if suffix in PARQUET_SUFFIXES:
                columns[table], tables[table] = _parse_parquet(content, path.name)
            else:
                try:
                    columns[table], tables[table] = _parse_csv(content, table)
                except csv.Error as exc:
                    raise DatasetError(f"cannot read {filename}: {exc}") from exc
        candidate = Dataset(name=name, tables=tables, columns=columns)
        validate_dataset(candidate)

        target = self._runtime_path(name)
        staging = self.runtime_dir / f".{name}.tmp"
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True)
        candidate.write_csvs(staging)
        meta: dict[str, Any] = {
            "name": name,
            "sha256": candidate.sha256(),
            "tables": {k: len(v) for k, v in candidate.tables.items()},
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        (staging / "meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True))
        if target.exists():
            shutil.rmtree(target)
        staging.rename(target)
        self._cache.pop(name, None)
        return DatasetInfo(
            name=name,
            sha256=meta["sha256"],
            tables=meta["tables"],
            source="upload",
            created_at=meta["created_at"],
        )

    def delete(self, name: str) -> bool:
        if name == self.seed_name:
            raise DatasetError("the shipped dataset cannot be deleted")
        path = self._checked_runtime_path(name)
        if not (path / "meta.json").exists():
            return False
        shutil.rmtree(path)
        self._cache.pop(name, None)
        return True
