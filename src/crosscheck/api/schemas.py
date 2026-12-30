"""Typed response models.

These are the API's public contract: they render in the OpenAPI schema, they are
validated on the way out, and they keep the console, the SDK and the MCP server
from drifting apart.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator

from ..models import Event, FinalAnswer, Receipt


class ErrorOut(BaseModel):
    """The body of every error response (`{"detail": "..."}`)."""

    detail: str


class HealthOut(BaseModel):
    ok: bool
    dataset: str
    dataset_sha256: str
    datasets: int
    model: str
    model_name: str = ""
    warehouse_backend: str = "in-memory-sqlite"
    oracle_configured: bool = False
    assurance_policy: str = "optional"
    declared_metrics: int = 0
    tolerance: dict[str, float] = Field(default_factory=dict)


class DatasetOut(BaseModel):
    name: str
    sha256: str
    tables: dict[str, int]
    source: str
    created_at: str | None = None
    metrics: list[str] = Field(default_factory=list)


class DemoDatasetOut(BaseModel):
    name: str
    sha256: str
    tables: dict[str, int]
    sample_question: str


class DatasetDeletedOut(BaseModel):
    deleted: str


class RunCreatedOut(BaseModel):
    run_id: str
    status: str
    replayed: bool = False


class RunRecordOut(BaseModel):
    id: str
    question: str
    dataset: str
    status: str
    config: dict[str, Any]
    created_at: str
    updated_at: str
    answer: FinalAnswer | None = None


class ClaimOut(BaseModel):
    id: str
    run_id: str
    attempt: int
    role: str
    method: str
    text: str
    artifact_id: str | None = None
    verdict: str | None = None
    created_at: str


class RunDetailOut(BaseModel):
    escalation: dict[str, Any] | None = None
    failure: dict[str, Any] | None = None
    run: RunRecordOut
    answer: FinalAnswer | None = None
    receipt_hash: str | None = None
    claims: list[ClaimOut] = Field(default_factory=list)
    chain_valid: bool = True
    parts: list[RunRecordOut] = Field(default_factory=list)
    ranking: dict[str, Any] | None = None
    comparison: dict[str, Any] | None = None
    series: dict[str, Any] | None = None
    assurance: str = ""
    model_mode: str = ""
    external_truth: bool = False


class CheckOut(BaseModel):
    name: str
    ok: bool
    detail: str


class VerifyOut(BaseModel):
    ok: bool
    checks: list[CheckOut]
    provenance_checked: bool = False
    external_truth: bool = False


class VerifyReceiptIn(BaseModel, extra="forbid"):
    receipt: Receipt

    @model_validator(mode="before")
    @classmethod
    def _wrap_raw_receipt(cls, value: Any) -> Any:
        """Accept a bare receipt body as well as {"receipt": ...}."""
        if (
            isinstance(value, dict)
            and "receipt" not in value
            and "receipts" not in value
            and "run_id" in value
        ):
            return {"receipt": value}
        return value


class VerifyBatchIn(BaseModel, extra="forbid"):
    receipts: list[Receipt] = Field(min_length=1)


class VerifyReceiptOut(VerifyOut):
    receipt_hash: str
    run_id: str
    assurance: str
    model_mode: str


class VerifyBatchOut(BaseModel):
    ok: bool
    count: int
    verified: int
    receipts: list[VerifyReceiptOut]


class SealReceiptOut(BaseModel):
    receipt: Receipt


class ControlTotalIn(BaseModel):
    dataset_sha256: str = Field(min_length=64, max_length=64)
    metric: str = Field(min_length=1, max_length=80)
    filters: dict[str, str] = Field(default_factory=dict)
    expected: float = Field(allow_inf_nan=False)
    label: str = Field(default="", max_length=200)


class ControlTotalOut(BaseModel):
    dataset_sha256: str
    metric: str
    filters: dict[str, str]
    expected: float
    label: str


class ControlTotalListOut(BaseModel):
    totals: list[ControlTotalOut]


class MetricContractOut(BaseModel):
    name: str
    label: str
    unit: str
    requires: list[str]
    keywords: list[str]


class MetricContractsOut(BaseModel):
    metrics: list[MetricContractOut]


class MetricContractRegisteredOut(MetricContractsOut):
    registered: list[str]


class ResumeOut(BaseModel):
    run_id: str
    status: str
    answer: FinalAnswer | None = None


# Re-exported so the OpenAPI components have stable, meaningful names.
__all__ = [
    "CheckOut",
    "ClaimOut",
    "DatasetDeletedOut",
    "DatasetOut",
    "ErrorOut",
    "DemoDatasetOut",
    "Event",
    "HealthOut",
    "Receipt",
    "ResumeOut",
    "RunCreatedOut",
    "RunDetailOut",
    "RunRecordOut",
    "SealReceiptOut",
    "VerifyBatchIn",
    "VerifyBatchOut",
    "VerifyOut",
    "ControlTotalIn",
    "ControlTotalOut",
    "ControlTotalListOut",
    "MetricContractOut",
    "MetricContractsOut",
    "MetricContractRegisteredOut",
    "VerifyReceiptIn",
    "VerifyReceiptOut",
]
