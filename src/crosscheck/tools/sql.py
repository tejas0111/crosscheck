"""Read-only SQL execution against an in-memory copy of the dataset.

Guardrails, in order:
1. one read-only in-memory database per run, so nothing an agent does can persist
   (`close()` releases it; the data is rebuilt only if the sandbox is reused after);
2. statement allowlist (SELECT/WITH only, no DDL/DML/ATTACH/PRAGMA);
3. `PRAGMA query_only` and a progress handler (time limit);
4. a row cap, with an explicit `truncated` flag rather than silently losing rows.

The sandbox never touches the filesystem - the dataset is loaded from memory.
"""

from __future__ import annotations

import random
import re
import secrets
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ..dataset import Dataset
from ..protocol import within_tolerance

_COMMENT = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)
_FORBIDDEN = re.compile(
    r"\b(attach|detach|pragma|vacuum|insert|update|delete|drop|alter|create|replace|"
    r"reindex|analyze|load_extension|backup|restore)\b",
    re.IGNORECASE,
)


class SQLError(RuntimeError):
    """The query was rejected or failed inside the sandbox."""


@dataclass
class SQLResult:
    sql: str
    columns: list[str]
    rows: list[list[Any]] = field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    elapsed_ms: float = 0.0

    def scalar(self) -> Any:
        if not self.rows or not self.rows[0]:
            return None
        return self.rows[0][0]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sql": self.sql,
            "columns": self.columns,
            "rows": self.rows,
            "row_count": self.row_count,
            "truncated": self.truncated,
            "elapsed_ms": round(self.elapsed_ms, 3),
        }


class SQLSandbox:
    def __init__(self, dataset: Dataset, row_limit: int = 500, time_limit_s: float = 5.0) -> None:
        self._dataset = dataset
        self._row_limit = row_limit
        self._time_limit_s = time_limit_s
        self._conn: sqlite3.Connection | None = None
        self.builds = 0

    def _connection(self) -> sqlite3.Connection:
        """Build the in-memory database once per run and reuse it read-only."""
        if self._conn is None:
            self._conn = self._connect()
            self.builds += 1
        return self._conn

    def uses_dataset(self, sql: str) -> bool:
        """True when SQLite's own parser resolves a read of a dataset table.

        A raw text search can be fooled by a comment or a string literal, so the
        check uses the authorizer on an `EXPLAIN`: it sees real table reads, not
        words in the query text.
        """
        return bool(self._table_reads(sql) & {t.lower() for t in self._dataset.table_names})

    def _table_reads(self, sql: str) -> set[str]:
        conn = self._connection()
        reads: set[str] = set()

        def authorizer(action: int, table: str | None, _column: str | None, *_rest) -> int:
            if action == sqlite3.SQLITE_READ and table:
                reads.add(table.lower())
            return sqlite3.SQLITE_OK

        conn.set_authorizer(authorizer)
        try:
            conn.execute("EXPLAIN " + self._check(sql)).fetchall()
        except sqlite3.Error as exc:
            raise SQLError(f"sqlite: {exc}") from exc
        finally:
            conn.set_authorizer(None)
        return reads

    def _perturbed_dataset(self) -> Dataset:
        """A fresh random challenge copy: numeric measures shift, rows are doubled.

        Every row is duplicated with a consistent new entity key, so *any* filter
        group's count doubles and any numeric measure moves - no legitimate aggregate
        can be falsely rejected on a small filtered subset. The factor and key suffix
        are drawn per call, so a canned query cannot fingerprint the challenge copy.
        """
        rng = random.Random(secrets.randbits(64))
        factor = rng.uniform(1.15, 2.2)
        shift = rng.uniform(0.05, 0.5)
        suffix = "~" + secrets.token_hex(4)
        tables: dict[str, list[dict[str, Any]]] = {}
        for table, rows in self._dataset.tables.items():
            columns = self._dataset.columns_for(table)
            numeric = {
                col
                for col in columns
                if col != "id"
                and not col.endswith("_id")
                and any(
                    isinstance(r.get(col), (int, float))
                    and not isinstance(r.get(col), bool)
                    for r in rows
                    if r.get(col) is not None
                )
            }
            doubled = []
            for row in rows:
                scaled = dict(row)
                for col in numeric:
                    value = scaled.get(col)
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        scaled[col] = round(float(value) * factor + shift, 4)
                clone = dict(scaled)
                for col in columns:
                    if col == "id" or col.endswith("_id"):
                        value = clone.get(col)
                        if isinstance(value, str):
                            clone[col] = value + suffix
                        elif isinstance(value, int) and not isinstance(value, bool):
                            clone[col] = value + 10**9
                doubled.extend([scaled, clone])
            tables[table] = doubled
        return Dataset(name=self._dataset.name, tables=tables, columns=self._dataset.columns)

    def derives_value(
        self,
        sql: str,
        baseline: float,
        expected_fn: Callable[[Dataset], float] | None = None,
        probes: int = 3,
    ) -> bool:
        """True when the query's answer tracks the data on fresh challenge copies.

        Naming a table is not a derivation: `SELECT 97653.58 FROM orders LIMIT 1`
        reads `orders` yet returns the same constant on any dataset. Re-run the
        query on `probes` different randomly perturbed copies; the value must move
        every time, and, when the metric's independent method is known, agree with
        it on every copy. That binds the SQL result to the same derivation as the
        verifier, so a canned number or a fingerprinting branch cannot pass.
        """
        self._check(sql)
        for _ in range(probes):
            perturbed = self._perturbed_dataset()
            probe = SQLSandbox(perturbed, self._row_limit, self._time_limit_s)
            try:
                result = probe.execute(sql)
            except SQLError:
                return False
            finally:
                probe.close()
            scalar = result.scalar()
            if scalar is None or within_tolerance(float(scalar), baseline):
                return False
            if expected_fn is not None and not within_tolerance(
                float(scalar), expected_fn(perturbed)
            ):
                return False
        return True

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> SQLSandbox:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    # -- guardrails ------------------------------------------------------------
    @staticmethod
    def _check(sql: str) -> str:
        if not sql or not sql.strip():
            raise SQLError("empty statement")
        stripped = _COMMENT.sub(" ", sql).strip()
        if ";" in stripped.rstrip(";"):
            raise SQLError("multiple statements are not allowed")
        if _FORBIDDEN.search(stripped):
            raise SQLError("statement contains a forbidden keyword")
        head = stripped.lower()
        if not (head.startswith("select") or head.startswith("with")):
            raise SQLError("only SELECT / WITH statements are allowed")
        return stripped

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(":memory:")
        conn.enable_load_extension(False)
        for table, rows in self._dataset.tables.items():
            columns = self._dataset.columns_for(table)
            if not columns:
                continue
            # Infer from the values that exist: a NULL must not force a numeric
            # column to TEXT (which would sort lexicographically).
            present = {
                col: [r.get(col) for r in rows if r.get(col) is not None] for col in columns
            }
            types = {
                col: (
                    "INTEGER"
                    if present[col] and all(isinstance(v, int) for v in present[col])
                    else "REAL"
                    if present[col] and all(isinstance(v, (int, float)) for v in present[col])
                    else "TEXT"
                )
                for col in columns
            }
            col_sql = ", ".join(f'"{c}" {types[c]}' for c in columns)
            conn.execute(f'CREATE TABLE "{table}" ({col_sql})')
            if rows:
                placeholders = ", ".join("?" for _ in columns)
                conn.executemany(
                    f'INSERT INTO "{table}" VALUES ({placeholders})',
                    [tuple(r.get(c) for c in columns) for r in rows],
                )
        conn.execute("PRAGMA query_only = ON")
        return conn

    # -- execution -------------------------------------------------------------
    def execute(self, sql: str) -> SQLResult:
        self._check(sql)
        started = time.monotonic()
        deadline = started + self._time_limit_s
        conn = self._connection()
        try:
            def progress() -> int:
                return 1 if time.monotonic() > deadline else 0

            conn.set_progress_handler(progress, 2000)
            cur = conn.execute(sql)
            columns = [d[0] for d in cur.description] if cur.description else []
            fetched = cur.fetchmany(self._row_limit + 1)
            truncated = len(fetched) > self._row_limit
            rows = [list(r) for r in fetched[: self._row_limit]]
        except sqlite3.Error as exc:
            raise SQLError(f"sqlite: {exc}") from exc
        finally:
            # Never leak this call's deadline into the next query on the same connection.
            conn.set_progress_handler(None, 0)
        return SQLResult(
            sql=sql,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            elapsed_ms=(time.monotonic() - started) * 1000,
        )
