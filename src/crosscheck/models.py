"""Typed contracts shared by agents, the protocol and the API.

Every agent output is a pydantic model. A model response that does not validate is
rejected and retried with the validation error; it is never coerced into shape.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


def utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def canonical_json(value: Any) -> str:
    """Stable JSON used for hashing (sorted keys, no whitespace)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class RunStatus(StrEnum):
    CREATED = "CREATED"
    PLANNING = "PLANNING"
    PROPOSING = "PROPOSING"
    EXECUTING = "EXECUTING"
    CHALLENGING = "CHALLENGING"
    ACCEPTED = "ACCEPTED"
    DISPUTED = "DISPUTED"
    ADJUDICATING = "ADJUDICATING"
    RETRYING = "RETRYING"
    ESCALATED = "ESCALATED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class SubQuestion(BaseModel):
    id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    metric: str = Field(min_length=1)
    filters: dict[str, str] = Field(default_factory=dict)


class Plan(BaseModel):
    sub_questions: list[SubQuestion] = Field(min_length=1)
    success_criteria: str = Field(min_length=1)


class Proposal(BaseModel):
    """The analyst's claim. It is only admissible with an executable query."""

    claim: str = Field(min_length=1)
    value: float
    unit: str = "USD"
    sql: str = Field(min_length=1)
    method: Literal["sql"] = "sql"
    reasoning: str = ""

    @field_validator("sql")
    @classmethod
    def _must_select(cls, v: str) -> str:
        head = v.lstrip().lower()
        if not (head.startswith("select") or head.startswith("with")):
            raise ValueError("sql must be a read-only SELECT/WITH statement")
        return v


class Challenge(BaseModel):
    """The verifier's independent re-derivation. A different method is mandatory."""

    agrees: bool
    value: float
    method: Literal["recompute"] = "recompute"
    reasoning: str = ""
    detail: dict[str, Any] = Field(default_factory=dict)


class Ruling(BaseModel):
    culprit: Literal["analyst", "verifier", "data", "none"]
    critique: str
    actionable: bool = True


class Verdict(BaseModel):
    kind: Literal["ACCEPTED", "DISPUTED"]
    proposal_value: float
    challenge_value: float
    delta: float
    rationale: str


class Artifact(BaseModel):
    id: str
    run_id: str
    kind: Literal["sql_result", "recompute_result", "plan", "receipt"]
    sha256: str
    content: dict[str, Any]
    created_at: str = Field(default_factory=utcnow)


class Event(BaseModel):
    run_id: str
    seq: int
    type: str
    actor: str
    payload: dict[str, Any]
    prev_hash: str
    hash: str
    ts: str


class FinalAnswer(BaseModel):
    value: float
    unit: str
    display: str
    confidence: Literal["verified", "escalated"]
    attempts: int


class ReceiptStep(BaseModel):
    claim: str
    method: str
    value: float
    artifact_sha256: str
    detail: dict[str, Any] = Field(default_factory=dict)
    inputs: dict[str, Any] = Field(default_factory=dict)


class Receipt(BaseModel):
    """A tamper-evident record of an answer *and of the correction that produced it*.

    The hash is a checksum over the content, not a signature: it detects accidental or
    unsophisticated tampering, while the real defence is that verification re-executes
    every recorded method against the dataset.

    `rejected_steps` is the attempt that failed verification; `rulings` is why it was
    rejected. Re-verifying the receipt re-executes the wrong method too, so the record
    proves the system caught a real error rather than asserting it.
    """

    version: int = 1
    run_id: str
    question: str
    dataset: str
    dataset_sha256: str
    answer: FinalAnswer
    steps: list[ReceiptStep]
    rejected_steps: list[ReceiptStep] = Field(default_factory=list)
    rulings: list[Ruling] = Field(default_factory=list)
    events_hash: str
    receipt_hash: str = ""
    signature: str = ""

    def sealed(self) -> Receipt:
        body = self.model_dump(exclude={"receipt_hash", "signature"})
        return self.model_copy(update={"receipt_hash": sha256_text(canonical_json(body))})

    def verify_seal(self) -> bool:
        body = self.model_dump(exclude={"receipt_hash", "signature"})
        return self.receipt_hash == sha256_text(canonical_json(body))

    def signed(self, key: str) -> Receipt:
        """HMAC the receipt hash with a key the run operator holds.

        Symmetric: it proves the signer knew the key, not who they are. The hash alone
        proves nothing against a forger, who can recompute it; this cannot be
        recomputed without the key.
        """
        digest = hmac.new(key.encode("utf-8"), self.receipt_hash.encode("utf-8"), hashlib.sha256)
        return self.model_copy(update={"signature": digest.hexdigest()})

    def verify_signature(self, key: str) -> bool:
        if not self.signature or not key:
            return False
        expected = hmac.new(
            key.encode("utf-8"), self.receipt_hash.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(self.signature, expected)
