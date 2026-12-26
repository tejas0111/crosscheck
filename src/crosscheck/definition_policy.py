"""Owner-approved business definitions for receipt verification.

A receipt seals the exact versioned definition it certified (for example
`revenue:booked-all-statuses-v1`). Setting `CROSSCHECK_APPROVED_DEFINITIONS`
to a comma-separated list lets the dataset owner pin the definitions their
finance team has signed off on; `verify_receipt` then rejects any receipt
carrying an unapproved definition, even when both methods agreed and the hash
chain is intact.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import Receipt
    from .receipts import Check


def parse_approved_definitions(raw: str) -> set[str]:
    """Parse a comma-separated list of approved definition strings."""
    return {item.strip() for item in raw.split(",") if item.strip()}


def approved_for(settings: object) -> set[str] | None:
    """Return the configured approved set, or None when approval is not pinned."""
    approved = settings.approved_definition_set()  # type: ignore[attr-defined]
    return approved or None


def approved_definition_check(
    receipt: Receipt, approved: set[str] | None
) -> Check | None:
    """Return a failing check when the receipt's definition is not approved."""
    if not approved:
        return None
    from .receipts import Check

    if not receipt.definition:
        return Check(
            "definition.approved",
            False,
            f"receipt carries no definition; owner requires one of {sorted(approved)}",
        )
    ok = receipt.definition in approved
    return Check(
        "definition.approved",
        ok,
        f"receipt definition {receipt.definition!r} is "
        + ("owner-approved" if ok else f"not in {sorted(approved)}"),
    )
