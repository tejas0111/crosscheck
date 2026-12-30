"""Operator-supplied reconciliation control totals (e.g. a GL extract).

Both derivation methods can share a wrong business definition. Setting
`CROSSCHECK_RECONCILIATION` (or the runtime console/API control-total control) to a
JSON file of operator-supplied totals lets a
finance team bind acceptance to numbers their ledger/GL produced, independently
of Crosscheck's own metric implementations.

Format::

    {
      "<dataset_sha256>": [
        {"metric": "revenue", "filters": {"segment": "enterprise", ...},
         "expected": 97653.58}
      ]
    }

A matching entry must agree with the accepted answer within the configured tolerance
policy (default: 0.01 absolute); otherwise the run escalates without a receipt and
receipt verification fails.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def load_reconciliation(path: str | None = None) -> dict[str, Any]:
    """Load operator-supplied control totals from `path` or CROSSCHECK_RECONCILIATION."""
    raw = path if path is not None else os.environ.get("CROSSCHECK_RECONCILIATION", "")
    if not raw:
        return {}
    data = json.loads(Path(raw).read_text())
    if not isinstance(data, dict):
        raise ValueError("reconciliation file must contain a JSON object")
    return data


def merge_totals(*layers: dict[str, Any] | None) -> dict[str, Any]:
    """Merge totals maps in precedence order, keeping the first match per slice."""
    merged: dict[str, Any] = {}
    seen: dict[str, set[tuple[str, str]]] = {}
    for layer in layers:
        if not isinstance(layer, dict):
            continue
        for digest, entries in layer.items():
            if not isinstance(entries, list):
                continue
            out = merged.setdefault(digest, [])
            keys = seen.setdefault(digest, set())
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                try:
                    key = (
                        str(entry["metric"]),
                        json.dumps(entry.get("filters", {}), sort_keys=True),
                    )
                except KeyError:
                    continue
                if key in keys:
                    continue
                keys.add(key)
                out.append(entry)
    return {digest: entries for digest, entries in merged.items() if entries}


def matching_entry(
    reconciliation: dict[str, Any] | None,
    dataset_sha256: str,
    metric: str,
    filters: dict[str, str],
) -> dict[str, Any] | None:
    """Return the control-total entry for this exact dataset/metric/filter slice."""
    if not reconciliation:
        return None
    entries = reconciliation.get(dataset_sha256)
    if not isinstance(entries, list):
        return None
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if entry.get("metric") == metric and entry.get("filters", {}) == filters:
            value = entry.get("expected")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return entry
    return None


def expected_total(
    reconciliation: dict[str, Any] | None,
    dataset_sha256: str,
    metric: str,
    filters: dict[str, str],
) -> float | None:
    """Return the operator-supplied control total for this exact slice."""
    entry = matching_entry(reconciliation, dataset_sha256, metric, filters)
    return float(entry["expected"]) if entry is not None else None
