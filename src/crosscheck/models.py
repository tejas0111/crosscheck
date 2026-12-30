"""Typed contracts shared by agents, the protocol and the API.

Every agent output is a pydantic model. A model response that does not validate is
rejected and retried with the validation error; it is never coerced into shape.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


def utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _ed25519_private(key: str):
    """The key as an Ed25519 private key, or None (the `signing` extra may be absent)."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        loaded = serialization.load_pem_private_key(key.encode(), password=None)
        return loaded if isinstance(loaded, Ed25519PrivateKey) else None
    except Exception:  # noqa: BLE001 - not a PEM private key, or no cryptography installed
        return None


def _ed25519_public(key: str):
    """The key as an Ed25519 public key (a private key is accepted and reduced)."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PrivateKey,
            Ed25519PublicKey,
        )

        try:
            loaded_public = serialization.load_pem_public_key(key.encode())
        except Exception:  # noqa: BLE001 - maybe the caller passed the private key
            loaded_private = serialization.load_pem_private_key(key.encode(), password=None)
            if isinstance(loaded_private, Ed25519PrivateKey):
                return loaded_private.public_key()
            return None
        return loaded_public if isinstance(loaded_public, Ed25519PublicKey) else None
    except Exception:  # noqa: BLE001 - not a PEM key, or no cryptography installed
        return None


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
    # Optional executable second derivation proposed by a model in online mode;
    # sealed in the receipt and re-executed by verify_receipt.
    model_derivation: dict[str, Any] = Field(default_factory=dict)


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
    metric: str = ""
    filters: dict[str, str] = Field(default_factory=dict)
    # Actual execution provenance: offline-policy, online, or online-fallback.
    model_mode: str = ""
    definition: str = ""
    oracle_sha256: str = ""
    assurance: str = ""  # same-snapshot | independent-source
    # Explicit bool for new receipts; None only on legacy receipts sealed before the
    # field existed. True means the receipt binds an independent oracle dataset/db or
    # an operator-supplied control total; false means same-snapshot evidence only.
    external_truth: bool | None = None
    # The operator control total that applied when this answer was accepted. Sealed
    # with the receipt so changing the live control total later does not retroactively
    # invalidate evidence issued under the earlier total.
    reconciliation_expected: float | None = None
    # The numeric agreement rule used to accept this answer, sealed so verification
    # uses the same policy. Empty on legacy receipts, which fall back to 0.01 absolute.
    tolerance: dict[str, float] = Field(default_factory=dict)
    model_derivation: dict[str, Any] = Field(default_factory=dict)
    receipt_hash: str = ""
    signature: str = ""
    signature_algorithm: str = ""

    _UNSIGNED = {"receipt_hash", "signature", "signature_algorithm"}

    def _body(self) -> dict:
        """The sealed body. Empty binding fields are left out, so old receipts keep
        the hash they were sealed with."""
        body = self.model_dump(exclude=self._UNSIGNED)
        if not self.metric:
            body.pop("metric", None)
        if not self.filters:
            body.pop("filters", None)
        if not self.model_mode:
            body.pop("model_mode", None)
        if not self.definition:
            body.pop("definition", None)
        if not self.oracle_sha256:
            body.pop("oracle_sha256", None)
        if not self.assurance:
            body.pop("assurance", None)
        if self.external_truth is None:
            body.pop("external_truth", None)
        if self.reconciliation_expected is None:
            body.pop("reconciliation_expected", None)
        if not self.tolerance:
            body.pop("tolerance", None)
        if not self.model_derivation:
            body.pop("model_derivation", None)
        return body

    def has_external_truth_evidence(self) -> bool:
        """Whether the sealed receipt carries independent external evidence."""
        return bool(self.oracle_sha256) or self.reconciliation_expected is not None

    @property
    def effective_external_truth(self) -> bool:
        """The guarantee implied by sealed evidence (also resolves legacy receipts).

        Explicit new receipts must agree with this; verification rejects mismatches.
        Legacy receipts without the field derive the value instead of defaulting false.
        """
        return self.has_external_truth_evidence()

    def sealed(self) -> Receipt:
        return self.model_copy(update={"receipt_hash": sha256_text(canonical_json(self._body()))})

    def verify_seal(self) -> bool:
        if self.receipt_hash == sha256_text(canonical_json(self._body())):
            return True
        # Receipts issued before external_truth: false was included in the hash body
        # omitted the field. Accept that exact legacy digest only for an explicit false;
        # flipping false<->true still invalidates the seal or signature.
        if self.external_truth is False:
            legacy = self._body()
            legacy.pop("external_truth", None)
            return self.receipt_hash == sha256_text(canonical_json(legacy))
        return False

    def signed(self, key: str) -> Receipt:
        """Sign the receipt hash.

        An Ed25519 private key (PEM, needs the `signing` extra) gives a signature
        anyone with the public key can verify. Anything else is a shared secret,
        used as HMAC-SHA256: it proves key possession, not identity.
        """
        private = _ed25519_private(key)
        if private is not None:
            signature = base64.b64encode(private.sign(self.receipt_hash.encode())).decode()
            return self.model_copy(
                update={"signature": signature, "signature_algorithm": "ed25519"}
            )
        if _ed25519_public(key) is not None:
            raise ValueError("signing requires an Ed25519 private key, not a public key")
        digest = hmac.new(key.encode("utf-8"), self.receipt_hash.encode("utf-8"), hashlib.sha256)
        return self.model_copy(
            update={"signature": digest.hexdigest(), "signature_algorithm": "hmac-sha256"}
        )

    def verify_signature(self, key: str) -> bool:
        """Verify only the algorithm the *trusted key* supports, never one the receipt names."""
        if not self.signature or not key:
            return False
        public = _ed25519_public(key)
        if public is not None:
            if self.signature_algorithm != "ed25519":
                return False
            try:
                public.verify(base64.b64decode(self.signature), self.receipt_hash.encode())
            except Exception:  # noqa: BLE001 - an invalid signature is a False, not a crash
                return False
            return True
        if self.signature_algorithm != "hmac-sha256":
            return False
        expected = hmac.new(
            key.encode("utf-8"), self.receipt_hash.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(self.signature, expected)


class RefusalRecord(BaseModel):
    """A signed record that a run refused to publish an answer, and why.

    Escalation is a first-class outcome: when the protocol stops without a verified
    answer (a control-total mismatch, exhausted retries, no data), no receipt exists.
    The refusal record proves *that refusal* happened - which question, dataset and
    run, the recorded reason and verdicts - without certifying any number. It uses
    the same seal and Ed25519 signing scheme as a receipt so an auditor can verify
    that the block is authentic, not a look-alike.
    """

    kind: Literal["refusal"] = "refusal"
    version: int = 1
    run_id: str
    question: str
    dataset: str
    dataset_sha256: str
    refused_at: str
    attempts: int = 1
    reason: str
    verdicts: list[str] = Field(default_factory=list)
    events_hash: str
    model_mode: str = ""
    record_hash: str = ""
    signature: str = ""
    signature_algorithm: str = ""

    _UNSIGNED = {"record_hash", "signature", "signature_algorithm"}

    def _body(self) -> dict:
        body = self.model_dump(exclude=self._UNSIGNED)
        if not self.verdicts:
            body.pop("verdicts", None)
        if not self.model_mode:
            body.pop("model_mode", None)
        return body

    def sealed(self) -> RefusalRecord:
        return self.model_copy(update={"record_hash": sha256_text(canonical_json(self._body()))})

    def verify_seal(self) -> bool:
        return self.record_hash == sha256_text(canonical_json(self._body()))

    def signed(self, key: str) -> RefusalRecord:
        private = _ed25519_private(key)
        if private is not None:
            signature = base64.b64encode(private.sign(self.record_hash.encode())).decode()
            return self.model_copy(
                update={"signature": signature, "signature_algorithm": "ed25519"}
            )
        if _ed25519_public(key) is not None:
            raise ValueError("signing requires an Ed25519 private key, not a public key")
        digest = hmac.new(key.encode("utf-8"), self.record_hash.encode("utf-8"), hashlib.sha256)
        return self.model_copy(
            update={"signature": digest.hexdigest(), "signature_algorithm": "hmac-sha256"}
        )

    def verify_signature(self, key: str) -> bool:
        if not self.signature or not key:
            return False
        public = _ed25519_public(key)
        if public is not None:
            if self.signature_algorithm != "ed25519":
                return False
            try:
                public.verify(base64.b64decode(self.signature), self.record_hash.encode())
            except Exception:  # noqa: BLE001 - an invalid signature is a False, not a crash
                return False
            return True
        if self.signature_algorithm != "hmac-sha256":
            return False
        expected = hmac.new(
            key.encode("utf-8"), self.record_hash.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(self.signature, expected)
