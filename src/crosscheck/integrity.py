"""Structural checks shared by uploads, run binding and receipt replay."""

from collections import Counter

from .dataset import Dataset

PRIMARY_KEYS = {
    "orders": "order_id",
    "order_items": "item_id",
    "refunds": "refund_id",
    "customers": "customer_id",
    "products": "product_id",
    "accounts": "account_id",
    "subscriptions": "subscription_id",
    "users": "user_id",
    "tickets": "ticket_id",
    "ticket_events": "event_id",
}
# Each child references the identically named primary key of its parent.
REFERENCES = {
    "orders": ("order_items", "refunds"),
    "customers": ("orders",),
    "products": ("order_items",),
    "accounts": ("subscriptions", "users"),
    "tickets": ("ticket_events",),
}


def _key(value: object) -> str:
    # Strip whitespace so that " O-1001" and "O-1001" are treated as the same key.
    if value is None:
        return ""
    stripped = str(value).strip()
    return "" if not stripped else stripped


def check_integrity(dataset: Dataset) -> tuple[list[str], str]:
    """Return applied constraints and a bounded diagnostic; skip absent optional IDs."""
    checks: list[str] = []
    failures: list[str] = []

    def report(problem: str, counts: Counter[str]) -> None:
        if counts:
            examples = ", ".join(repr(k[:80]) if k else "<missing>" for k in sorted(counts)[:3])
            total = counts.total()
            rows_label = "row" if total == 1 else "rows"
            ids_label = "ID" if len(counts) == 1 else "IDs"
            failures.append(
                f"{problem}: {total} {rows_label}, {len(counts)} {ids_label} ({examples})"
            )

    for table, column in PRIMARY_KEYS.items():
        rows = dataset.tables.get(table)
        if rows is None or (rows and not any(column in row for row in rows)):
            continue
        parent = f"{table}.{column}"
        checks.append(parent)
        counts = Counter(_key(row.get(column)) for row in rows)
        if "" in counts:
            report(f"missing {parent}", Counter({"": counts.pop("")}))
        report(f"duplicate {parent}", Counter({k: n for k, n in counts.items() if n > 1}))
        for child in REFERENCES.get(table, ()):
            children = dataset.tables.get(child, [])
            if not any(column in row for row in children):
                continue
            link = f"{child}.{column} -> {parent}"
            checks.append(link)
            keys = (_key(row.get(column)) for row in children)
            report(f"orphan {link}", Counter(k for k in keys if k not in counts))
    return checks, "Snapshot integrity failed: " + "; ".join(failures) if failures else ""
