"""Declarative metric contracts: add a metric with data, not a package edit.

A contract JSON file declares a metric's two methods and how a question recognises
it. The SQL side is a template with a single safe `{filters}` slot; the independent
side combines plain-Python row walks with ratios and differences. Both are
bound to the same declared filters and re-executed on challenge copies by the usual
protocol and receipt verifier.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .metrics import (
    BUILTIN_LABELS,
    PACKS,
    MetricDefinition,
    custom_metric,
    register_metric,
    unregister_metric,
)
from .tools.sql import _FORBIDDEN  # noqa: SLF001 - share the SQL guardrail

_OPERANDS = {"ratio": ("numerator", "denominator"), "difference": ("left", "right")}
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PLACEHOLDERS = re.compile(r"\{([^}]*)\}")


class ContractError(ValueError):
    """A metric contract cannot be registered safely."""


def _sql_filters(filter_table: str, filters: dict[str, str]) -> str:
    """Safe WHERE clause from closed-vocabulary filters."""
    parts: list[str] = []
    for key, column in (
        ("segment", "segment"),
        ("status", "status"),
        ("region", "region"),
    ):
        if filters.get(key):
            value = str(filters[key]).replace("'", "''")
            parts.append(f"{filter_table}.{column} = '{value}'")
    if filters.get("start"):
        value = str(filters["start"]).replace("'", "''")
        parts.append(f"{filter_table}.created_at >= '{value}'")
    if filters.get("end"):
        value = str(filters["end"]).replace("'", "''")
        parts.append(f"{filter_table}.created_at <= '{value}'")
    return " AND ".join(parts) if parts else "1=1"


def _sql_template(template: str, filter_table: str):
    def render(filters: dict[str, str]) -> str:
        return template.replace("{filters}", _sql_filters(filter_table, filters or {}))

    return render


def _check_sql(template: str) -> None:
    if not isinstance(template, str):
        raise ContractError("SQL template must be a string")
    placeholders = set(_PLACEHOLDERS.findall(template))
    if placeholders - {"filters"}:
        raise ContractError(f"unknown SQL placeholders {sorted(placeholders - {'filters'})}")
    cleaned = template.replace("{filters}", "1=1")
    if _FORBIDDEN.search(cleaned):
        raise ContractError("SQL template contains a forbidden keyword")
    head = re.sub(r"--[^\n]*|/\*.*?\*/", " ", cleaned, flags=re.DOTALL).strip().lower()
    if not (head.startswith("select") or head.startswith("with")):
        raise ContractError("SQL template must be a SELECT / WITH statement")


def _validate_spec(
    spec: Any, path: str, requires: list[str], filter_table: str, depth: int = 0
) -> set[str]:
    """Validate the expression tree and collect join keys for upload checks."""
    if not isinstance(spec, dict):
        raise ContractError(f"{path} must be an object")
    op = spec.get("op")
    if not isinstance(op, str) or op not in (*_OPERANDS, "count", "sum", "avg"):
        raise ContractError(f"{path}: unsupported op {op!r}")
    if op in _OPERANDS:
        if depth >= 2:
            raise ContractError(f"{path}: maximum composition depth is 2")
        operands = _OPERANDS[op]
        extra = spec.keys() - {"op", *operands}
        if extra:
            raise ContractError(f"{path}: unexpected keys for {op}: {sorted(extra)}")
        keys: set[str] = set()
        for key in operands:
            keys.update(
                _validate_spec(spec.get(key), f"{path}.{key}", requires, filter_table, depth + 1)
            )
        return keys

    extra = spec.keys() - {"op", "table", "field", "join_key"}
    if extra:
        raise ContractError(f"{path}: unexpected keys for {op}: {sorted(extra)}")
    table = spec.get("table")
    if table not in requires:
        raise ContractError(f"{path}.table must be one of 'requires'")
    join_key = spec.get("join_key")
    if (table != filter_table or join_key is not None) and (
        not isinstance(join_key, str) or not _IDENTIFIER.fullmatch(join_key)
    ):
        raise ContractError(f"{path}.join_key must be a valid identifier for {table}")
    field = spec.get("field")
    if op == "count" and depth and "field" in spec:
        raise ContractError(f"{path}: field is only allowed for sum or avg")
    if (op != "count" or field is not None) and (
        not isinstance(field, str) or not _IDENTIFIER.fullmatch(field)
    ):
        raise ContractError(f"{path}: {op} requires a valid 'field'")
    return {join_key} if join_key else set()


def _row_walk(name: str, spec: dict[str, Any], filter_table: str):
    def independent(
        dataset, segment=None, start=None, end=None, status=None, region=None
    ) -> dict[str, Any]:
        parent = [
            row
            for row in dataset.table(filter_table)
            if (not segment or row.get("segment") == segment)
            and (not status or row.get("status") == status)
            and (not region or row.get("region") == region)
            and (not start or str(row.get("created_at", "")) >= start)
            and (not end or str(row.get("created_at", "")) <= end)
        ]

        def evaluate(node: dict[str, Any]) -> tuple[float, int]:
            op = node["op"]
            if op in _OPERANDS:
                first, second = _OPERANDS[op]
                left, _ = evaluate(node[first])
                right, _ = evaluate(node[second])
                if op == "difference":
                    return left - right, len(parent)
                if right == 0:
                    raise ValueError(f"no data for {name}")
                return left / right, len(parent)

            rows = parent
            if node["table"] != filter_table:
                key = node["join_key"]
                ids = {str(row[key]) for row in parent if row.get(key) is not None}
                rows = [
                    row
                    for row in dataset.table(node["table"])
                    if str(row.get(key)) in ids
                ]
            field = node.get("field")
            if op == "count" and field is None:
                return float(len(rows)), len(rows)
            values = [float(row[field]) for row in rows if row.get(field) is not None]
            if op == "count":
                return float(len(values)), len(rows)
            if op == "sum":
                return sum(values), len(rows)
            if not values:
                raise ValueError(f"no data for {name}")
            return sum(values) / len(values), len(rows)

        value, row_count = evaluate(spec)
        return {
            "method": "recompute",
            "metric": name,
            "value": round(value, 6),
            "saw_status": status or "",
            "saw_region": region or "",
            "rows": row_count,
        }

    return independent


def _numeric_fields(spec: Any) -> set[tuple[str, str]]:
    """(table, field) pairs read as numeric values by an independent expression."""
    found: set[tuple[str, str]] = set()
    if not isinstance(spec, dict):
        return found
    op = spec.get("op")
    if op in _OPERANDS:
        for key in _OPERANDS[op]:
            found.update(_numeric_fields(spec.get(key)))
    else:
        field = spec.get("field")
        table = spec.get("table")
        if isinstance(table, str) and isinstance(field, str):
            found.add((table, field))
    return found


def _validate(contract: dict[str, Any]) -> MetricDefinition:
    if not isinstance(contract, dict):
        raise ContractError("each metric must be an object")
    name = contract.get("name")
    if not isinstance(name, str) or not _IDENTIFIER.match(name):
        raise ContractError(f"invalid metric name {name!r}")
    requires = contract.get("requires")
    if not isinstance(requires, list) or not requires or not all(
        isinstance(t, str) and _IDENTIFIER.match(t) for t in requires
    ):
        raise ContractError(f"{name}: 'requires' must list table names")
    filter_table = contract.get("filter_table")
    if not isinstance(filter_table, str) or filter_table not in requires:
        raise ContractError(f"{name}: filter_table must be one of 'requires'")
    first_pass = contract.get("first_pass_sql", "")
    verified = contract.get("verified_sql", first_pass)
    if not isinstance(first_pass, str) or not isinstance(verified, str):
        raise ContractError(f"{name}: SQL templates must be strings")
    _check_sql(first_pass)
    _check_sql(verified)
    join_keys = _validate_spec(
        contract.get("independent"), f"{name}: independent", requires, filter_table
    )
    keywords = contract.get("keywords", [name.replace("_", " ")])
    if not isinstance(keywords, list) or not all(
        isinstance(k, str) and k.strip() for k in keywords
    ):
        raise ContractError(f"{name}: 'keywords' must be a list of strings")
    pack_name = contract.get("pack_name", "")
    if pack_name and not isinstance(pack_name, str):
        raise ContractError(f"{name}: pack_name must be a string")
    statuses = contract.get("statuses", [])
    if not isinstance(statuses, list) or not all(
        isinstance(s, str) and _IDENTIFIER.match(s) for s in statuses
    ):
        raise ContractError(f"{name}: statuses must be a list of words")
    return MetricDefinition(
        name=name,
        label=str(contract.get("label", name.replace("_", " ").title())),
        unit=str(contract.get("unit", "")),
        tables=frozenset(requires),
        first_pass_sql=_sql_template(first_pass, filter_table),
        verified_sql=_sql_template(verified, filter_table),
        independent=_row_walk(name, contract["independent"], filter_table),
        keywords=tuple(keywords),
        pack_name=pack_name,
        requires=frozenset(requires),
        statuses=tuple(contract.get("statuses", ())),
        filter_table=filter_table,
        join_key=next(iter(join_keys)) if len(join_keys) == 1 else "",
        numeric_fields=tuple(sorted(_numeric_fields(contract["independent"]))),
    )


_LOADED_SIGNATURES: dict[str, str] = {}
_RAW_CONTRACTS: dict[str, dict[str, Any]] = {}


def prepare_contracts(
    body: Any,
) -> tuple[list[dict[str, Any]], list[MetricDefinition], list[tuple[str, MetricDefinition, str]]]:
    """Validate and pre-check a contract object without mutating global state.

    Returns (raw metrics, all definitions, new definitions to register). Callers that
    persist an operator's contract can write the file first and then call
    ``commit_contracts`` so a rejected or failed write never leaves memory-only
    metrics behind. Nothing is registered until commit.
    """
    if not isinstance(body, dict) or not isinstance(body.get("metrics"), list):
        raise ContractError("contract file must contain a 'metrics' list")
    raw_metrics = body["metrics"]
    if not raw_metrics:
        raise ContractError("contract must declare at least one metric")
    definitions = [_validate(contract) for contract in raw_metrics]
    seen: dict[str, str] = {}
    pending: list[tuple[str, MetricDefinition, str]] = []
    for raw, definition in zip(raw_metrics, definitions, strict=True):
        signature = json.dumps(raw, sort_keys=True, default=str)
        name = definition.name
        if name in seen:
            raise ContractError(f"metric {name!r} is declared more than once in this contract")
        seen[name] = signature
        existing = custom_metric(name)
        if existing is not None:
            previous = _LOADED_SIGNATURES.get(name)
            if previous is not None and previous != signature:
                raise ContractError(
                    f"metric {name!r} is already registered with a different contract"
                )
            continue
        if name in BUILTIN_LABELS or any(name in pack.metrics for pack in PACKS):
            raise ContractError(f"metric {name!r} already exists")
        pending.append((name, definition, signature))
    return raw_metrics, definitions, pending


def commit_contracts(
    definitions: list[MetricDefinition],
    pending: list[tuple[str, MetricDefinition, str]],
    raw_metrics: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Register prepared definitions all-or-nothing; roll back on unexpected failure."""
    registered: list[str] = []
    try:
        for name, definition, signature in pending:
            register_metric(definition)
            _LOADED_SIGNATURES[name] = signature
            registered.append(name)
    except ValueError as exc:
        for name in registered:
            unregister_metric(name)
            _LOADED_SIGNATURES.pop(name, None)
        raise ContractError(str(exc)) from exc
    if raw_metrics is not None:
        for raw, definition in zip(raw_metrics, definitions, strict=True):
            _RAW_CONTRACTS[definition.name] = raw
    return [definition.name for definition in definitions]


def declared_metric_names() -> list[str]:
    """Sorted names of the metric contracts currently registered at runtime."""
    return sorted(_RAW_CONTRACTS)


def raw_contract(name: str) -> dict[str, Any] | None:
    """The operator's raw JSON contract for a registered declared metric, if known."""
    return _RAW_CONTRACTS.get(name)


def register_contracts(body: Any) -> list[str]:
    """Validate and register every metric in a contract JSON object.

    Idempotent for identical definitions: re-loading the same contract is a no-op
    (so a CLI process can load contracts for both run and verify, or an operator
    can re-post the saved file), while a different definition under an already
    registered name is rejected. No file IO: callers may persist the object.
    """
    raw, definitions, pending = prepare_contracts(body)
    return commit_contracts(definitions, pending, raw)


def load_contracts(path: str | Path) -> list[str]:
    """Load and register every metric in a contract JSON file."""
    file = Path(path)
    try:
        body = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot read metric contracts: {exc}") from exc
    return register_contracts(body)


def load_configured_contracts(settings: Any) -> list[str]:
    """Load env-configured contracts and the runtime-persisted contract file.

    Shared by the API, CLI and MCP so a metric registered from the console is
    known to `run`, `verify`, `verify-all` and MCP tool calls in new processes.
    """
    names: list[str] = []
    seen: set[str] = set()
    sources: list[Path] = []
    configured = str(getattr(settings, "metric_contracts", "") or "")
    if configured:
        sources.append(Path(configured))
    from .config import scope_data_dir

    runtime = (
        scope_data_dir(
            str(getattr(settings, "data_dir", "var")),
            str(getattr(settings, "workspace", "")),
        )
        / "metric_contracts.json"
    )
    if runtime.is_file() and all(runtime.resolve() != source.resolve() for source in sources):
        sources.append(runtime)
    for source in sources:
        if not source.is_file():
            if configured and source == Path(configured):
                raise ContractError(f"cannot read metric contracts: {source} does not exist")
            continue
        for name in load_contracts(source):
            if name not in seen:
                seen.add(name)
                names.append(name)
    return names
