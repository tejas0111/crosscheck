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
from ..tolerance import DEFAULT_TOLERANCE, TolerancePolicy

_COMMENT = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)
_FORBIDDEN = re.compile(
    r"\b(attach|detach|pragma|vacuum|insert|update|delete|drop|alter|create|replace|"
    r"reindex|analyze|load_extension|backup|restore)\b",
    re.IGNORECASE,
)
_NUM_LITERAL = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w.])")
# A numeric answer hidden in a string literal and CAST to REAL/DECIMAL is still
# a memorized literal: detect it before string masking.
_NUMERIC_STRING = re.compile(r"'([-+]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)'")
_STRING = re.compile(r"'(?:''|[^'])*'")
# Type parameters such as DECIMAL(10,2) are schema declarations, not constants.
_TYPE_SPEC = re.compile(
    r"\b(?:DECIMAL|NUMERIC|VARCHAR|CHAR)\s*\(\s*\d+\s*(?:,\s*\d+)?\s*\)",
    re.IGNORECASE,
)
# Predicate thresholds, LIMIT/OFFSET and unit-scale factors are ordinary SQL,
# not memorized answers; mask them before scanning a branch expression.
_PREDICATE_LITERAL = re.compile(
    r"(?:>|>=|<|<=|=|!=|<>|\bBETWEEN)\s*[-+]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"
)
_LIMIT_CLAUSE = re.compile(r"\b(?:LIMIT|OFFSET)\s+\d+\b", re.IGNORECASE)
_SCALE_FACTOR = re.compile(r"(?<=[*/])\s*\d{1,4}(?![\w.])")
_CASE_BRANCH = re.compile(
    r"\b(?:THEN|ELSE)\b(.*?)(?=\b(?:WHEN|THEN|ELSE|END)\b|$)",
    re.IGNORECASE | re.DOTALL,
)
_IIF_CALL = re.compile(r"\bIIF\s*\(", re.IGNORECASE)


def _mask_non_answer_constants(text: str) -> str:
    return _SCALE_FACTOR.sub(
        " 1",
        _LIMIT_CLAUSE.sub(
            "LIMIT 0",
            _PREDICATE_LITERAL.sub(
                " = 0", _TYPE_SPEC.sub("NUMERIC", _STRING.sub("''", text))
            ),
        ),
    )


def _answer_scale_literal(expr: str) -> bool:
    """Any answer-scale numeric constant (int, decimal, exponent or numeric string)."""
    if any(
        abs(float(m.group(1))) >= 10.0 for m in _NUMERIC_STRING.finditer(expr)
    ):
        return True
    return any(
        float(m.group(0)) >= 10.0
        for m in _NUM_LITERAL.finditer(_mask_non_answer_constants(expr))
    )


def _iif_args(text: str, start: int) -> list[str]:
    """Split IIF(cond, true_expr, false_expr) on top-level commas."""
    args: list[str] = []
    buf: list[str] = []
    depth = 1
    i = start
    while i < len(text) and depth:
        char = text[i]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                break
        elif char == "," and depth == 1:
            args.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(char)
        i += 1
    args.append("".join(buf))
    return args


def has_constant_case_branch(sql: str) -> bool:
    """True when a CASE/IIF branch can return a memorized answer-scale literal.

    A branch that switches between a canned constant and an honest derivation on
    challenge copies defeats data perturbation. Constants elsewhere in the query
    (predicates, BETWEEN/IN lists, LIMIT, type parameters, unit-scale factors) are
    legitimate SQL: those queries are bound by two independent derivation probes
    against the independent recompute instead of being rejected by a blanket ban.
    """
    # Keep string literals intact while locating branches so a numeric answer
    # hidden in a CAST('...') string is still seen; _answer_scale_literal masks
    # strings after checking for numeric-string constants.
    uncommented = _COMMENT.sub(" ", sql)
    for match in _CASE_BRANCH.finditer(uncommented):
        if _answer_scale_literal(match.group(1)):
            return True
    for match in _IIF_CALL.finditer(uncommented):
        for arg in _iif_args(uncommented, match.end())[1:]:
            if _answer_scale_literal(arg):
                return True
    return False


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


def probe_agrees(
    scalar: float,
    baseline: float,
    expected: float | None,
    tolerance: TolerancePolicy | None = None,
) -> bool:
    """Scaling can preserve zero. Prechecks defer its confirmation to acceptance."""
    policy = tolerance or DEFAULT_TOLERANCE
    moved = not policy.within(scalar, baseline)
    if moved:
        return expected is None or policy.within(scalar, expected)
    return (
        policy.within_zero(baseline)
        and policy.within_zero(scalar)
        and (expected is None or policy.within_zero(expected))
    )


def probe_ambiguous(
    scalar: float, baseline: float, tolerance: TolerancePolicy | None = None
) -> bool:
    """A non-zero baseline can be hit by chance on one random challenge draw.

    A constant query hits it on *every* draw; each derives_value loop therefore
    retries a bounded number of extra probes before rejecting. Zero baselines are
    never ambiguous: ``probe_agrees`` treats them explicitly instead.
    """
    policy = tolerance or DEFAULT_TOLERANCE
    return policy.within(scalar, baseline) and not policy.within_zero(baseline)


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
        """A fresh random challenge copy with no fixed fingerprint.

        Each row is repeated `copies` (2-4, drawn per call) with collision-free,
        shape-preserving entity keys shared across all tables so joins stay
        consistent, and numeric measures are scaled by a fresh random factor.
        Every filter group's count and every numeric measure moves, so no
        legitimate aggregate is falsely rejected, while a canned query cannot
        recognise the challenge copy by a marker substring or a fixed row count.
        """
        rng = random.Random(secrets.randbits(64))
        factor = rng.uniform(1.15, 2.2)
        shift = rng.uniform(0.05, 0.5)
        copies = rng.randint(2, 3)

        # Collect every entity key and its shape so clones are unique and joins remain
        # consistent across orders, order_items, refunds, accounts, subscriptions...
        keys: dict[Any, tuple[str, int, int]] = {}
        for rows in self._dataset.tables.values():
            for row in rows:
                for col, value in row.items():
                    if col != "id" and not col.endswith("_id"):
                        continue
                    if isinstance(value, int) and not isinstance(value, bool):
                        keys.setdefault(value, ("int", 0, 0))
                    elif isinstance(value, str):
                        match = re.search(r"(\d+)$", value)
                        if match:
                            keys.setdefault(
                                value,
                                ("str", int(match.group(1)), len(match.group(1))),
                            )
                        else:
                            keys.setdefault(value, ("word", 0, len(value)))
        max_num = max(
            (v[1] for v in keys.values() if v[0] in {"int", "str"}), default=0
        )
        base = max_num + 1 + rng.randint(1000, 10_000)
        counter = 0
        clone_keys: dict[Any, list[Any]] = {}
        for value, (kind, _num, text_width) in keys.items():
            variants = [value]
            for _ in range(copies - 1):
                counter += 1
                candidate = base + counter
                if kind == "int":
                    variants.append(candidate)
                elif kind == "str":
                    prefix = re.sub(r"\d+$", "", str(value)) or "K-"
                    variants.append(prefix + str(candidate).zfill(max(text_width, 6)))
                else:
                    variants.append(str(value) + str(candidate))
            clone_keys[value] = variants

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
            perturbed: list[dict[str, Any]] = []
            for row in rows:
                for copy_index in range(copies):
                    clone = dict(row)
                    for col in numeric:
                        value = clone.get(col)
                        if isinstance(value, (int, float)) and not isinstance(value, bool):
                            # Match the dataset's 2-decimal numeric formatting so a
                            # challenge copy cannot be fingerprinted by decimal places.
                            clone[col] = round(float(value) * factor + shift, 2)
                    if copy_index:
                        for col in columns:
                            if col == "id" or col.endswith("_id"):
                                value = clone.get(col)
                                mapped = clone_keys.get(value)
                                if mapped is not None:
                                    clone[col] = mapped[copy_index]
                    perturbed.append(clone)
            tables[table] = perturbed
        return Dataset(name=self._dataset.name, tables=tables, columns=self._dataset.columns)

    def derives_value(
        self,
        sql: str,
        baseline: float,
        expected_fn: Callable[[Dataset], float] | None = None,
        probes: int = 2,
        tolerance: TolerancePolicy | None = None,
    ) -> bool:
        """True when the query's answer tracks the data on fresh challenge copies.

        Naming a table is not a derivation: `SELECT 97653.58 FROM orders LIMIT 1`
        reads `orders` yet returns the same constant on any dataset. Re-run the
        query on `probes` different randomly perturbed copies. Nonzero values must
        move, and every probe must agree with the independent method when known.
        """
        self._check(sql)
        confirmed = 0
        for _ in range(probes + 2):
            perturbed = self._perturbed_dataset()
            probe = SQLSandbox(perturbed, self._row_limit, self._time_limit_s)
            try:
                result = probe.execute(sql)
            except SQLError:
                return False
            finally:
                probe.close()
            scalar = result.scalar()
            if scalar is None:
                return False
            expected = expected_fn(perturbed) if expected_fn is not None else None
            scalar_f = float(scalar)
            if probe_agrees(scalar_f, baseline, expected, tolerance):
                confirmed += 1
                if confirmed >= probes:
                    return True
            elif not probe_ambiguous(scalar_f, baseline, tolerance):
                return False
        return False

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
        masked = _STRING.sub("''", stripped)
        if ";" in masked.rstrip(";"):
            raise SQLError("multiple statements are not allowed")
        if _FORBIDDEN.search(masked):
            raise SQLError("statement contains a forbidden keyword")
        head = stripped.lower()
        if not (head.startswith("select") or head.startswith("with")):
            raise SQLError("only SELECT / WITH statements are allowed")
        return stripped

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(":memory:")
        # Keep SQLite's sort/temp B-trees in memory: analytic queries must not fail
        # or slow down because a host's temp directory is full.
        conn.execute("PRAGMA temp_store=MEMORY")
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
        checked = self._check(sql)
        started = time.monotonic()
        deadline = started + self._time_limit_s
        conn = self._connection()
        try:
            def progress() -> int:
                return 1 if time.monotonic() > deadline else 0

            conn.set_progress_handler(progress, 2000)
            cur = conn.execute(checked)
            columns = [d[0] for d in cur.description] if cur.description else []
            fetched = cur.fetchmany(self._row_limit + 1)
            truncated = len(fetched) > self._row_limit
            rows = [list(r) for r in fetched[: self._row_limit]]
        except sqlite3.Error as exc:
            raise SQLError(f"sqlite: {exc}") from exc
        finally:
            # Never leak this call's deadline into the next query on the same connection.
            conn.set_progress_handler(None, 0)
        # Record the original statement for content-addressed artifact hashes;
        # only the comment-stripped `checked` text is ever executed.
        return SQLResult(
            sql=sql,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            elapsed_ms=(time.monotonic() - started) * 1000,
        )
