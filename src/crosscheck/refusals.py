"""Build and verify signed refusal records for escalated runs.

A refused run publishes no answer and no receipt. The refusal record is the
auditable other half of the promise: anyone can check *that* the system blocked
publication, for which question, dataset hash and reason, under the same Ed25519
issuer key as the receipts. It never carries a number or a confidence value.
"""

from __future__ import annotations

from typing import Any

from .models import RefusalRecord, sha256_text
from .receipts import Check
from .store import substantive_events


def build_refusal(
    record: dict[str, Any], events: list[Any], key: str = ""
) -> RefusalRecord | None:
    """Return the signed refusal record for an escalated run, or None."""
    created = next((event for event in events if event.type == "run.created"), None)
    escalated = next(
        (event for event in reversed(events) if event.type == "run.escalated"), None
    )
    if created is None or escalated is None:
        return None
    payload = escalated.payload or {}
    created_payload = created.payload or {}
    if any(event.type == "model.fallback" for event in events):
        model_mode = "online-fallback"
    elif any(event.type == "model.called" for event in events):
        model_mode = "online"
    else:
        model_mode = "offline-policy"
    verdicts = [
        str((event.payload or {}).get("kind"))
        for event in events
        if event.type == "verdict.rendered" and (event.payload or {}).get("kind")
    ]
    refusal = RefusalRecord(
        run_id=str(record.get("id") or created_payload.get("run_id") or ""),
        question=str(record.get("question") or created_payload.get("question") or ""),
        dataset=str(record.get("dataset") or created_payload.get("dataset") or ""),
        dataset_sha256=str(created_payload.get("dataset_sha256") or ""),
        refused_at=str(escalated.ts or ""),
        attempts=0 if payload.get("attempts") is None else int(payload["attempts"]),
        reason=str(payload.get("reason") or "escalated without a recorded reason"),
        verdicts=verdicts,
        events_hash=sha256_text("".join(event.hash for event in substantive_events(events))),
        model_mode=model_mode,
    ).sealed()
    if key:
        refusal = refusal.signed(key)
    return refusal


def verify_refusal(
    record: RefusalRecord,
    key: str = "",
    require_signature: bool = False,
) -> list[Check]:
    """Check a refusal record's structure, seal and optional issuer signature."""
    checks = [
        Check("kind", record.kind == "refusal", f"record kind {record.kind!r}"),
        Check(
            "fields",
            bool(
                record.run_id
                and record.question
                and record.dataset
                and len(record.dataset_sha256) == 64
                and record.reason
                and record.refused_at
            ),
            "run id, question, dataset hash, refusal time and reason are present",
        ),
        Check("seal", record.verify_seal(), f"record hash {record.record_hash[:16]}..."),
    ]
    if record.signature:
        ok = bool(key) and record.verify_signature(key)
        detail = (
            f"{record.signature_algorithm} signature on {record.record_hash[:16]}..."
            if key
            else "no trusted key supplied to check the signature"
        )
        checks.append(Check("signature", ok, detail))
    elif require_signature:
        checks.append(
            Check("signature", False, "a signature is required but the record is unsigned")
        )
    return checks
