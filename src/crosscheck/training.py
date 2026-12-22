"""Turn disputes into training data.

Every adjudicated disagreement is a labelled example: the question, the wrong claim,
the independent evidence, the adjudicator's critique and the corrected claim - with
provenance back to the exact events. This is the continual-improvement loop the
Adaption Labs credits are for: crosscheck generates high-quality, verified data about
where an agent went wrong, and the data can be exported as JSONL for a later adapter
refresh.
"""

from __future__ import annotations

from typing import Any

from .models import Event


def _first(events: list[Event], type_: str, attempt: int | None = None) -> Event | None:
    for event in events:
        if event.type != type_:
            continue
        if attempt is not None and event.payload.get("attempt") != attempt:
            continue
        return event
    return None


def dispute_example(run_id: str, question: str, events: list[Event]) -> dict[str, Any] | None:
    """One JSONL-ready row, or None if the run had no adjudicated dispute."""
    verdicts = [e for e in events if e.type == "verdict.rendered"]
    disputed = next((e for e in verdicts if e.payload.get("kind") == "DISPUTED"), None)
    if disputed is None:
        return None
    ruling = _first(events, "adjudication.ruled")
    wrong = _first(events, "claim.proposed", attempt=0)
    corrected = _first(events, "claim.proposed", attempt=1)
    challenge = _first(events, "challenge.issued", attempt=0)
    if not (ruling and wrong and challenge):
        return None

    evidence = challenge.payload.get("detail", {})
    return {
        "task": "verify_numeric_claim",
        "question": question,
        "wrong_claim": {"value": wrong.payload.get("value"), "method": wrong.payload.get("method")},
        "wrong_query": wrong.payload.get("sql"),
        "independent_value": challenge.payload.get("value"),
        "independent_method": challenge.payload.get("method"),
        "evidence": {
            key: evidence.get(key)
            for key in (
                "item_rows",
                "refund_rows",
                "naive_join_rows",
                "duplicated_rows",
                "orders_with_multiple_refunds",
            )
        },
        "critique": ruling.payload.get("critique"),
        "culprit": ruling.payload.get("culprit"),
        "corrected_claim": (
            {"value": corrected.payload.get("value"), "query": corrected.payload.get("sql")}
            if corrected
            else None
        ),
        "verified": corrected is not None,
        "provenance": {
            "run_id": run_id,
            "event_hashes": {
                "wrong_claim": wrong.hash,
                "challenge": challenge.hash,
                "ruling": ruling.hash,
                "verdict": disputed.hash,
            },
        },
    }
