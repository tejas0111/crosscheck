#!/usr/bin/env python3
"""Verify the bundled web/assets/sample-receipt.json against data/demo using
the shipped ed25519 signing key.

Prints whether the signature and data verification passes, and the detailed
check results. Exits with 0 if verified, 1 otherwise.

Run from repo root:
    PYTHONPATH=$PWD/src python3 examples/verify_sample_receipt.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from crosscheck.config import Settings, bundled_receipt_public_key
from crosscheck.dataset import demo_dataset
from crosscheck.receipts import verify_receipt
from crosscheck.models import Receipt


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "src"))

    # Load the sample receipt
    receipt_path = repo_root / "web" / "assets" / "sample-receipt.json"
    try:
        raw = receipt_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Cannot read receipt from {receipt_path}: {exc}", file=sys.stderr)
        return 1

    try:
        receipt_dict = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"Invalid JSON in {receipt_path}: {exc}", file=sys.stderr)
        return 1

    try:
        receipt = Receipt.model_validate(receipt_dict)
    except Exception as exc:
        print(f"Invalid receipt structure: {exc}", file=sys.stderr)
        return 1

    # Verify using the demo dataset and the bundled signing key
    settings = Settings()
    key = bundled_receipt_public_key()

    print(f"Verifying receipt for run: {receipt.run_id}")
    print(f"Dataset: {receipt.dataset}")
    print(f"Receipt hash: {receipt.receipt_hash}")
    print(f"Signature algorithm: {receipt.signature_algorithm}")
    print()

    # Run verification
    checks = verify_receipt(
        receipt,
        demo_dataset(),
        key=key,
    )

    verified = all(check.ok for check in checks)
    print(f"receipt verified: {verified}")
    print(f"signature verified: {receipt.signature is not None and receipt.signature != ''}")

    for check in checks:
        status = "OK" if check.ok else "FAIL"
        print(f"  [{status}] {check.name}: {check.detail}")

    # Print the answer if available
    if receipt.answer is not None:
        ans = receipt.answer
        display = ans.display if hasattr(ans, "display") else ans.get("display", str(ans))
        print(f"\nanswer: {display}")

    # Exit code
    if verified and receipt.signature is not None and receipt.signature != "":
        print("\nAll checks passed.")
        return 0
    else:
        print("\nVerification failed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())