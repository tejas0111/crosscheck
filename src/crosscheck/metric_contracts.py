"""Declarative metric contracts: add a metric with data, not a package edit.

A contract JSON file declares a metric's two methods and how a question recognises
it. The SQL side is a template with a single safe `{filters}` slot; the independent
side is a plain-Python row walk over one table (count, sum or average). Both are
bound to the same declared filters and re-executed on challenge copies by the usual
protocol and receipt verifier.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .metrics import MetricDefinition, register_metric
from .tools.sql import _FORBIDDEN  # noqa: SLF001 - share the SQL guardrail

_ALLOWED_OPS = frozenset({"count", "sum", "avg"})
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


def _row_walk(
    name: str,
    table: str,
    op: str,
    field: str | None,
    filter_table: str,
    join_key: str | None = None,
):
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
        if table == filter_table:
            rows = parent
        else:
            # A child-table metric filters through matching parent keys, so the
            # independent row walk works on multi-table schemas without Python code.
            key = join_key or (filter_table.rstrip("s") + "_id")
            ids = {str(row.get(key)) for row in parent if row.get(key) is not None}
            rows = [
                row
                for row in dataset.table(table)
                if str(row.get(key)) in ids
            ]
        if op == "count" and field is None:
            value = float(len(rows))
        else:
            values = [
                float(row[field])
                for row in rows
                if row.get(field) is not None
            ]
            if op == "count":
                value = float(len(values))
            elif op == "sum":
                value = sum(values)
            else:  # avg
                if not values:
                    raise ValueError(f"no data for {name}")
                value = sum(values) / len(values)
        return {
            "method": "recompute",
            "metric": name,
            "value": round(value, 6),
            "saw_status": status or "",
            "saw_region": region or "",
            "rows": len(rows),
        }

    return independent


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
    independent = contract.get("independent")
    if not isinstance(independent, dict):
        raise ContractError(f"{name}: 'independent' must be an object")
    table = independent.get("table")
    if not isinstance(table, str):
        raise ContractError(f"{name}: independent.table must be a table name")
    op = independent.get("op")
    field = independent.get("field")
    if table not in requires:
        raise ContractError(f"{name}: independent.table must be one of 'requires'")
    join_key = independent.get("join_key")
    if table != filter_table:
        # Multi-table contracts must name the child's foreign key to the parent.
        if not (isinstance(join_key, str) and _IDENTIFIER.match(join_key)):
            raise ContractError(
                f"{name}: independent.join_key (identifier) is required when "
                "independent.table differs from filter_table"
            )
    elif join_key is not None and not (isinstance(join_key, str) and _IDENTIFIER.match(join_key)):
        raise ContractError(f"{name}: invalid independent.join_key")
    if op not in _ALLOWED_OPS:
        raise ContractError(f"{name}: unsupported independent op {op!r}")
    if op in {"sum", "avg"} and (not isinstance(field, str) or not _IDENTIFIER.match(field)):
        raise ContractError(f"{name}: {op} requires a valid 'field'")
    if field is not None and not (isinstance(field, str) and _IDENTIFIER.match(field)):
        raise ContractError(f"{name}: invalid field {field!r}")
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
        independent=_row_walk(name, table, op, field, filter_table, join_key),
        keywords=tuple(keywords),
        pack_name=pack_name,
        requires=frozenset(requires),
        statuses=tuple(contract.get("statuses", ())),
        filter_table=filter_table,
        join_key=join_key or "",
    )


def load_contracts(path: str | Path) -> list[str]:
    """Load and register every metric in a contract JSON file."""
    file = Path(path)
    try:
        body = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot read metric contracts: {exc}") from exc
    if not isinstance(body, dict) or not isinstance(body.get("metrics"), list):
        raise ContractError("contract file must contain a 'metrics' list")
    definitions = [_validate(contract) for contract in body["metrics"]]
    for definition in definitions:
        try:
            register_metric(definition)
        except ValueError as exc:
            raise ContractError(str(exc)) from exc
    return [definition.name for definition in definitions]
