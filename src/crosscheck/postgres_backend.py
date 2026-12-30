"""Read-only PostgreSQL pushdown backend with in-database challenge copies.

The SQL method, its randomized derivation challenge copies, and the independent
recompute for built-in metrics all execute inside PostgreSQL - no full-dataset
Python copy is materialised per probe. User SQL always runs inside a read-only
transaction; only the backend's own temporary challenge tables are written.
"""

from __future__ import annotations

import random
import re
import secrets
import time
from collections.abc import Callable
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

from .tolerance import TolerancePolicy
from .tools.sql import SQLError, SQLResult, SQLSandbox, probe_agrees, probe_ambiguous

_NUMERIC_TYPES = frozenset(
    {"smallint", "integer", "bigint", "real", "double precision", "numeric", "decimal"}
)
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _quote(name: str) -> str:
    if not _IDENT.match(name):
        raise SQLError(f"unsafe identifier {name!r}")
    return '"' + name + '"'


class PostgresBackend:
    """A SQLSandbox-compatible backend pushing execution down to PostgreSQL."""

    def __init__(self, dsn: str, row_limit: int = 500, time_limit_s: float = 5.0) -> None:
        try:
            import psycopg
        except ImportError as exc:
            raise SQLError("psycopg is not installed; pip install 'crosscheck[postgres]'") from exc
        self.dsn = dsn
        self.row_limit = row_limit
        self.time_limit_s = time_limit_s
        self.builds = 0
        self._conn: Any = None
        try:
            self._conn = psycopg.connect(dsn, autocommit=True)
            self._conn.execute(
                "SELECT set_config('statement_timeout', %s, false)",
                (str(int(time_limit_s * 1000)),),
            )
            rows = self._conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "ORDER BY table_name"
            ).fetchall()
            self.tables = [str(r[0]) for r in rows]
        except Exception as exc:  # noqa: BLE001 - surface connection failures loudly
            raise SQLError(f"postgres: {exc}") from exc
        if not self.tables:
            self.close()
            raise SQLError("the PostgreSQL database has no public tables")
        self._columns: dict[str, list[tuple[str, str]]] = {}
        for table in self.tables:
            info = self._conn.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
                (table,),
            ).fetchall()
            self._columns[table] = [(str(c), str(t)) for c, t in info]

    def close(self) -> None:
        if getattr(self, "_conn", None) is not None:
            with suppress(Exception):  # best effort on close
                self._drop_challenge_tables()
            self._conn.close()
            self._conn = None

    def __enter__(self) -> PostgresBackend:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _check(self, sql: str) -> str:
        return SQLSandbox._check(sql)  # noqa: SLF001 - shared statement allowlist

    @contextmanager
    def _read_only(self):
        """Run a statement in a PostgreSQL READ ONLY transaction."""
        assert self._conn is not None
        self._conn.execute("BEGIN READ ONLY")
        try:
            yield
        finally:
            try:
                self._conn.execute("COMMIT")
            except Exception:  # noqa: BLE001
                self._conn.execute("ROLLBACK")

    CHALLENGE_SCHEMA = "_cc_challenge"

    def challenge_tables(self) -> list[str]:
        """Active challenge tables in the dedicated challenge schema (normally none)."""
        if self._conn is None:
            return []
        rows = self._conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = %s",
            (self.CHALLENGE_SCHEMA,),
        ).fetchall()
        return sorted(str(r[0]) for r in rows)

    def uses_dataset(self, sql: str) -> bool:
        """True when PostgreSQL's logical plan scans one of this database's tables."""
        checked = self._check(sql)
        if self._conn is None:
            return False
        active = set(self.challenge_tables())
        try:
            with self._read_only():
                plan = "\n".join(
                    str(r[0])
                    for r in self._conn.execute("EXPLAIN " + checked).fetchall()
                )
        except Exception as exc:  # noqa: BLE001 - report the database's own error
            raise SQLError(f"postgres: {exc}") from exc
        for table in self.tables:
            if re.search(rf"\b{re.escape(table)}\b", plan):
                return True
        return any(re.search(rf"\b{re.escape(name)}\b", plan) for name in active)

    def execute(self, sql: str) -> SQLResult:
        checked = self._check(sql)
        if self._conn is None:
            raise SQLError("connection is closed")
        if not self.uses_dataset(checked):
            raise SQLError("the query does not read any of the dataset's tables")
        started = time.monotonic()
        try:
            with self._read_only():
                cur = self._conn.execute(checked)
                columns = [str(d[0]) for d in cur.description] if cur.description else []
                fetched = cur.fetchmany(self.row_limit + 1)
                truncated = len(fetched) > self.row_limit
                rows = [list(r) for r in fetched[: self.row_limit]]
        except Exception as exc:  # noqa: BLE001 - query error is a sandbox result
            raise SQLError(f"postgres: {exc}") from exc
        return SQLResult(
            sql=sql,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            elapsed_ms=(time.monotonic() - started) * 1000,
        )

    def _drop_challenge_tables(self) -> None:
        assert self._conn is not None
        self._conn.execute(f"DROP SCHEMA IF EXISTS {self.CHALLENGE_SCHEMA} CASCADE")
        self._conn.execute("SET search_path = public")

    def _challenge_tables(self) -> None:
        """Build randomized, collision-free 2-3x row clones entirely in PostgreSQL."""
        assert self._conn is not None
        rng = random.Random(secrets.randbits(64))
        factor = rng.uniform(1.15, 2.2)
        shift = rng.uniform(0.05, 0.5)
        copies = rng.randint(2, 3)
        table_cols = {table: list(self._columns[table]) for table in self.tables}
        lo: int | None = None
        hi: int | None = None
        for table in self.tables:
            for name, dtype in table_cols[table]:
                if name != "id" and not name.endswith("_id"):
                    continue
                q = _quote(name)
                if dtype in _NUMERIC_TYPES:
                    expr = f"CAST({q} AS BIGINT)"
                else:
                    expr = f"CASE WHEN {q} ~ '^[0-9]+$' THEN {q}::bigint END"
                low, high = self._conn.execute(
                    f'SELECT MIN({expr}), MAX({expr}) FROM public."{table}"'
                ).fetchone()
                if low is not None:
                    lo = int(low) if lo is None else min(lo, int(low))
                if high is not None:
                    hi = int(high) if hi is None else max(hi, int(high))
        span = (hi or 0) - (lo or 0)
        offset = span + rng.randint(1000, 10_000) + 1
        step = span + offset + 1
        self.builds += 1
        self._conn.execute(f"CREATE SCHEMA IF NOT EXISTS {self.CHALLENGE_SCHEMA}")
        for table in self.tables:
            cols = table_cols[table]
            selects: list[str] = []
            for name, dtype in cols:
                q = _quote(name)
                if name == "id" or name.endswith("_id"):
                    # Deterministic, collision-free remapping shared across all tables.
                    if dtype in _NUMERIC_TYPES:
                        selects.append(
                            f"(CAST({q} AS BIGINT) + %s + (g.copy_idx - 1) * %s) AS {q}"
                        )
                    else:
                        selects.append(
                            f"CASE WHEN {q} ~ '^[A-Za-z].*[0-9]$' "
                            f"THEN regexp_replace({q}, '([0-9]+)$', "
                            f"'\\1-' || g.copy_idx::text) "
                            f"WHEN {q} ~ '^[0-9]+$' "
                            f"THEN (CAST({q} AS BIGINT) + %s + "
                            f"(g.copy_idx - 1) * %s)::text "
                            f"ELSE {q} || '-' || g.copy_idx::text END AS {q}"
                        )
                elif dtype in _NUMERIC_TYPES:
                    selects.append(f"ROUND({q}::numeric * %s::numeric + %s::numeric, 2) AS {q}")
                else:
                    selects.append(f"{q} AS {q}")
            params: list[Any] = []
            for name, dtype in cols:
                if name == "id" or name.endswith("_id"):
                    params.extend([offset, step])
                elif dtype in _NUMERIC_TYPES:
                    params.extend([factor, shift])
            sql = (
                # UNLOGGED avoids WAL growth for throwaway challenge copies.
                f'CREATE UNLOGGED TABLE {self.CHALLENGE_SCHEMA}."{table}" AS '
                f'SELECT {", ".join(selects)} FROM public."{table}" '
                f"CROSS JOIN generate_series(1, %s) AS g(copy_idx)"
            )
            params.append(copies)
            self._conn.execute(sql, params)
            present = {c for c, _ in cols}
            for col in ("order_id", "account_id", "segment", "created_at"):
                if col in present:
                    self._conn.execute(
                        f'CREATE INDEX ON {self.CHALLENGE_SCHEMA}."{table}" ("{col}")'
                    )
            self._conn.execute(f'ANALYZE {self.CHALLENGE_SCHEMA}."{table}"')
        # Resolve unqualified table names to challenge copies ahead of public tables.
        self._conn.execute(f"SET search_path = {self.CHALLENGE_SCHEMA}, public")

    def snapshot(self, batch_size: int = 1000) -> Any:
        """Stream active tables into a Python Dataset (only for custom metrics)."""
        from .dataset import Dataset

        if self._conn is None:
            raise SQLError("connection is closed")
        tables: dict[str, list[dict[str, Any]]] = {}
        columns: dict[str, list[str]] = {}
        active = set(self.challenge_tables())
        for table in self.tables:
            schema = self.CHALLENGE_SCHEMA if table in active else "public"
            names = [c for c, _ in self._columns[table]]
            columns[table] = names
            cur = self._conn.execute(
                f'SELECT {", ".join(_quote(c) for c in names)} '
                f'FROM {schema}."{table}"'
            )
            rows: list[dict[str, Any]] = []
            while True:
                chunk = cur.fetchmany(batch_size)
                if not chunk:
                    break
                rows.extend(dict(zip(names, r, strict=True)) for r in chunk)
            tables[table] = rows
        name = Path(self.dsn.split("/")[-1]).stem or "postgres"
        return Dataset(name=name, tables=tables, columns=columns)

    def recompute_value(
        self, metric: str, filters: dict[str, str] | None = None
    ) -> float | None:
        """Independent row-level value computed in PostgreSQL, no Python snapshot."""
        from .duckdb_recompute import duckdb_recompute_value

        if self._conn is None:
            return None
        return duckdb_recompute_value(self._conn, metric, filters, placeholder="%s")

    def derives_value(
        self,
        sql: str,
        baseline: float,
        expected_fn: Callable[[Any], float] | None = None,
        probes: int = 2,
        recompute_spec: tuple[str, dict[str, str]] | None = None,
        tolerance: TolerancePolicy | None = None,
    ) -> bool:
        checked = self._check(sql)
        confirmed = 0
        for _ in range(probes + 2):
            self._drop_challenge_tables()
            try:
                self._challenge_tables()
                with self._read_only():
                    cur = self._conn.execute(checked)
                    row = cur.fetchone() if cur.description else None
                    scalar = row[0] if row else None
                if scalar is None:
                    return False
                expected: float | None = None
                if recompute_spec is not None:
                    with self._read_only():
                        expected = self.recompute_value(*recompute_spec)
                if expected is None and expected_fn is not None:
                    expected = expected_fn(self.snapshot())
                scalar_f = float(scalar)
                if probe_agrees(scalar_f, baseline, expected, tolerance):
                    confirmed += 1
                    if confirmed >= probes:
                        return True
                elif not probe_ambiguous(scalar_f, baseline, tolerance):
                    return False
            except (SQLError, ValueError, KeyError, Exception):  # noqa: BLE001
                return False
            finally:
                self._drop_challenge_tables()
                self._conn.execute("SET search_path = public")
        return False
