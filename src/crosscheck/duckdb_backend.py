"""Read-only DuckDB pushdown backend.

Unlike the default SQLite path (which materialises every table into Python and
copies it into an in-memory SQLite database), this backend keeps the rows in a
read-only DuckDB database. The analyst's SQL, the table-read check and the
randomized challenge copies all execute inside DuckDB; only the independent
Python recompute streams rows out in batches.

    backend = DuckDBBackend("warehouse.duckdb")
    result = backend.execute(sql)
"""

from __future__ import annotations

import random
import re
import secrets
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .dataset import Dataset
from .protocol import within_tolerance
from .tools.sql import SQLError, SQLResult, SQLSandbox

_NUMERIC_TYPES = frozenset(
    {"tinyint", "smallint", "integer", "bigint", "hugeint", "utinyint",
     "usmallint", "uinteger", "ubigint", "float", "double", "real"}
)
_TABLE_REF = re.compile(r"Table:\s*([^│\n]+)")


class DuckDBBackend:
    """A SQLSandbox-compatible backend that pushes execution down to DuckDB."""

    def __init__(
        self,
        path: str | Path,
        row_limit: int = 500,
        time_limit_s: float = 5.0,
    ) -> None:
        try:
            import duckdb
        except ImportError as exc:
            raise SQLError("duckdb is not installed; pip install 'crosscheck[duckdb]'") from exc
        file = Path(path)
        if not file.is_file():
            raise SQLError(f"no DuckDB database at {file}")
        self.path = file
        self.row_limit = row_limit
        self.time_limit_s = time_limit_s
        self._conn: Any = duckdb.connect(str(file), read_only=True)
        self._conn.execute("SET enable_external_access = false")
        # The logical plan keeps table references even when the physical plan
        # optimises a COUNT(*) into a metadata-only column scan.
        self._conn.execute("SET explain_output = 'all'")
        self.tables = sorted(
            str(row[0])
            for row in self._conn.execute("SHOW TABLES").fetchall()
        )
        if not self.tables:
            self.close()
            raise SQLError("the DuckDB database has no tables")
        self.builds = 0

    def close(self) -> None:
        if getattr(self, "_conn", None) is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> DuckDBBackend:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def temp_tables(self) -> list[str]:
        """Challenge tables currently active in this connection (normally none)."""
        if self._conn is None:
            return []
        rows = self._conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' "
            "AND table_catalog = 'temp'"
        ).fetchall()
        return sorted(str(r[0]) for r in rows)

    def _check(self, sql: str) -> str:
        return SQLSandbox._check(sql)  # noqa: SLF001 - shared statement allowlist

    def uses_dataset(self, sql: str) -> bool:
        """True when DuckDB's own physical plan scans a table of this database."""
        checked = self._check(sql)
        if self._conn is None:
            return False
        try:
            plan_rows = self._conn.execute("EXPLAIN " + checked).fetchall()
        except Exception as exc:  # noqa: BLE001 - report the database's own error
            raise SQLError(f"duckdb: {exc}") from exc
        plan = "\n".join(str(row[-1]) for row in plan_rows)
        referenced: set[str] = set()
        for match in _TABLE_REF.finditer(plan):
            tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", match.group(1))
            if tokens:
                referenced.add(tokens[-1].lower())
        return bool(referenced & {t.lower() for t in self.tables})

    def execute(self, sql: str) -> SQLResult:
        checked = self._check(sql)
        if self._conn is None:
            raise SQLError("connection is closed")
        if not self.uses_dataset(checked):
            raise SQLError("the query does not read any of the dataset's tables")
        started = time.monotonic()
        timer = threading.Timer(self.time_limit_s, self._conn.interrupt)
        timer.daemon = True
        timer.start()
        try:
            cur = self._conn.execute(checked)
            columns = [d[0] for d in cur.description] if cur.description else []
            fetched = cur.fetchmany(self.row_limit + 1)
            truncated = len(fetched) > self.row_limit
            rows = [list(r) for r in fetched[: self.row_limit]]
        except Exception as exc:  # noqa: BLE001 - a query error is a sandbox result
            raise SQLError(f"duckdb: {exc}") from exc
        finally:
            timer.cancel()
        return SQLResult(
            sql=sql,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            elapsed_ms=(time.monotonic() - started) * 1000,
        )

    def snapshot(self, batch_size: int = 1000) -> Dataset:
        """Stream the current tables (main or active challenge copies) into Python.

        Used only for the independent Python recompute on challenge copies, never
        for executing the SQL method.
        """
        if self._conn is None:
            raise SQLError("connection is closed")
        tables: dict[str, list[dict[str, Any]]] = {}
        columns: dict[str, list[str]] = {}
        for table in self.tables:
            names = [
                str(row[0])
                for row in self._conn.execute(f'DESCRIBE "{table}"').fetchall()
            ]
            columns[table] = names
            rows: list[dict[str, Any]] = []
            cur = self._conn.execute(f'SELECT * FROM "{table}"')
            while True:
                chunk = cur.fetchmany(batch_size)
                if not chunk:
                    break
                rows.extend(dict(zip(names, r, strict=True)) for r in chunk)
            tables[table] = rows
        return Dataset(name=self.path.stem, tables=tables, columns=columns)

    def _column_info(self, table: str) -> tuple[list[str], list[bool], list[bool]]:
        """Column names, declared numeric types, and numeric values stored as text."""
        assert self._conn is not None
        info = self._conn.execute(f'DESCRIBE main."{table}"').fetchall()
        names = [str(row[0]) for row in info]
        declared_numeric = [str(row[1]).lower().split("(")[0] in _NUMERIC_TYPES for row in info]
        text_numeric = []
        for name, is_num in zip(names, declared_numeric, strict=True):
            if is_num:
                text_numeric.append(False)
                continue
            row = self._conn.execute(
                f'SELECT COUNT(*) > 0 AND BOOL_AND(TRY_CAST("{name}" AS DOUBLE) IS NOT NULL) '
                f'FROM main."{table}" WHERE "{name}" IS NOT NULL'
            ).fetchone()
            text_numeric.append(bool(row and row[0]))
        return names, declared_numeric, text_numeric

    @staticmethod
    def _clone_expr(q: str, is_num: bool, salt: int) -> str:
        """A unique, join-consistent key expression with no fixed marker.

        HASH(q) + salt is deterministic per original ID within a probe (so joins
        across tables stay consistent), changes between probes, and has negligible
        collision probability.
        """
        if is_num:
            return f"(CAST({q} AS BIGINT) + {salt})"
        return (
            f"CASE WHEN REGEXP_MATCHES({q}, '[0-9]+$') "
            f"THEN REGEXP_REPLACE({q}, '[0-9]+$', CAST(HASH({q}) + {salt} AS VARCHAR)) "
            f"ELSE {q} || CAST(HASH({q}) + {salt} AS VARCHAR) END"
        )

    def _challenge_tables(self) -> None:
        """Build fresh randomized challenge copies as DuckDB temp tables."""
        assert self._conn is not None
        rng = random.Random(secrets.randbits(64))
        factor = rng.uniform(1.15, 2.2)
        shift = rng.uniform(0.05, 0.5)
        copies = rng.randint(2, 3)
        for table in self.tables:
            names, declared_numeric, text_numeric = self._column_info(table)
            scaled: list[str] = []
            for name, is_num, is_text_num in zip(
                names, declared_numeric, text_numeric, strict=True
            ):
                q = f'"{name}"'
                if is_num:
                    expr = f"ROUND(CAST({q} AS DOUBLE) * {factor} + {shift}, 4)"
                elif is_text_num:
                    shifted = f"ROUND(TRY_CAST({q} AS DOUBLE) * {factor} + {shift}, 4)"
                    expr = f"CAST({shifted} AS VARCHAR)"
                else:
                    expr = q
                scaled.append(f"{expr} AS {q}")
            clones: list[str] = []
            for _ in range(copies - 1):
                salt = rng.randint(10**6, 10**9)
                clone: list[str] = []
                for name, is_num, _is_text_num in zip(
                    names, declared_numeric, text_numeric, strict=True
                ):
                    q = f'"{name}"'
                    if name == "id" or name.endswith("_id"):
                        clone.append(f"{self._clone_expr(q, is_num, salt)} AS {q}")
                    else:
                        clone.append(f"{q} AS {q}")
                clones.append(" UNION ALL SELECT " + ", ".join(clone) + " FROM s")
            self._conn.execute(
                f'CREATE TEMP TABLE "{table}" AS '
                f'WITH s AS (SELECT {", ".join(scaled)} FROM main."{table}") '
                f'SELECT * FROM s{"".join(clones)}'
            )

    def _drop_challenge_tables(self) -> None:
        assert self._conn is not None
        for table in self.tables:
            self._conn.execute(f'DROP TABLE IF EXISTS temp.main."{table}"')

    def recompute_value(
        self, metric: str, filters: dict[str, str] | None = None
    ) -> float | None:
        """Independent row-level value computed in DuckDB, without a Python snapshot."""
        from .duckdb_recompute import duckdb_recompute_value

        if self._conn is None:
            return None
        return duckdb_recompute_value(self._conn, metric, filters)

    def derives_value(
        self,
        sql: str,
        baseline: float,
        expected_fn: Callable[[Dataset], float] | None = None,
        probes: int = 2,
        recompute_spec: tuple[str, dict[str, str]] | None = None,
    ) -> bool:
        """True when the answer tracks the data on fresh challenge copies."""
        checked = self._check(sql)
        for _ in range(probes):
            self._drop_challenge_tables()
            try:
                self._challenge_tables()
                scalar = self.execute(checked).scalar()
                if scalar is None or within_tolerance(float(scalar), baseline):
                    return False
                # Prefer streaming SQL recompute on the active challenge tables;
                # only custom metrics fall back to a Python snapshot row walk.
                expected: float | None = None
                if recompute_spec is not None:
                    expected = self.recompute_value(*recompute_spec)
                if expected is None and expected_fn is not None:
                    expected = expected_fn(self.snapshot())
                if expected is not None and not within_tolerance(float(scalar), expected):
                    return False
            except (SQLError, ValueError, KeyError):
                return False
            finally:
                self._drop_challenge_tables()
        return True
