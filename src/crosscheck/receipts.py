"""Build and re-verify receipts.

A receipt is a sealed, re-runnable record of an accepted answer. Verification
re-executes both methods against the dataset and checks the artifact hashes, so a
receipt for a changed dataset fails loudly instead of silently passing.
"""

from __future__ import annotations

from dataclasses import dataclass

from .dataset import Dataset
from .models import Receipt, canonical_json, sha256_text
from .protocol import TOLERANCE
from .tools.recompute import recompute_revenue
from .tools.sql import SQLSandbox


@dataclass
class Check:
    name: str
    ok: bool
    detail: str

    def line(self) -> str:
        mark = "PASS" if self.ok else "FAIL"
        return f"[{mark}] {self.name}: {self.detail}"


def sql_artifact_content(result_dict: dict) -> dict:
    """The deterministic part of a SQL result (no latency)."""
    content = dict(result_dict)
    content.pop("elapsed_ms", None)
    return content


def verify_receipt(receipt: Receipt, dataset: Dataset) -> list[Check]:
    checks: list[Check] = [
        Check("seal", receipt.verify_seal(), f"receipt hash {receipt.receipt_hash[:16]}..."),
        Check(
            "dataset",
            dataset.sha256() == receipt.dataset_sha256,
            f"expected {receipt.dataset_sha256[:16]}..., got {dataset.sha256()[:16]}...",
        ),
    ]
    sandbox = SQLSandbox(dataset)
    for index, step in enumerate(receipt.steps):
        if step.method == "sql":
            try:
                result = sandbox.execute(str(step.inputs.get("sql", "")))
            except Exception as exc:  # noqa: BLE001 - report, never crash the verifier
                checks.append(Check(f"step[{index}].sql", False, f"query failed: {exc}"))
                continue
            content = sql_artifact_content(result.to_dict())
            value = float(result.scalar() or 0.0)
        elif step.method == "recompute":
            evidence = recompute_revenue(dataset, **step.inputs)
            content = evidence
            value = float(evidence["value"])
        else:
            checks.append(Check(f"step[{index}].method", False, f"unknown method {step.method}"))
            continue
        digest = sha256_text(canonical_json(content))
        checks.append(
            Check(
                f"step[{index}].{step.method}.hash",
                digest == step.artifact_sha256,
                f"expected {step.artifact_sha256[:16]}..., got {digest[:16]}...",
            )
        )
        checks.append(
            Check(
                f"step[{index}].{step.method}.value",
                abs(value - step.value) <= TOLERANCE,
                f"expected {step.value:,.2f}, got {value:,.2f}",
            )
        )
    if receipt.steps:
        checks.append(
            Check(
                "answer",
                abs(receipt.answer.value - receipt.steps[-1].value) <= TOLERANCE,
                f"answer {receipt.answer.value:,.2f} vs evidence {receipt.steps[-1].value:,.2f}",
            )
        )
    return checks
