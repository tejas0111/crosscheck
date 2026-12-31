#!/usr/bin/env python3
"""Offline Crosscheck run: ask a question using Orchestrator/Settings/EventStore/RunStore
+ demo_dataset, no signing key required.

Outputs the answer, status, and receipt verification result, and writes a
temporary audit report to /tmp.

Run from repo root:
    PYTHONPATH=$PWD/src python3 examples/offline_run_and_report.py
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline Crosscheck: ask a question and verify the result"
    )
    parser.add_argument(
        "question",
        nargs="?",
        default="What was net revenue in Q3 for enterprise customers?",
        help="Question to ask the Crosscheck protocol",
    )
    parser.add_argument(
        "--report",
        default=None,
        help="Write audit report to this path (default: /tmp/crosscheck_report.html)",
    )
    args = parser.parse_args()

    # Resolve repo-relative paths
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "src"))

    settings = Settings()
    # Use the demo dataset warehouse
    warehouse = Warehouse(repo_root / "data/demo", settings.workspace_data_dir / "datasets")
    events = EventStore()
    runs = RunStore()

    orchestrator = Orchestrator(settings, events, runs, warehouse=warehouse)

    # Start the verification protocol
    outcomes = orchestrator.start_all(
        args.question,
        demo_dataset(),
        pace_ms=0,
    )

    # The last outcome has the final result
    outcome = outcomes[-1]

    print("dataset: demo")
    print(f"run:     {outcome.run_id}")
    print(f"status:  {outcome.status.value}")
    if outcome.answer is not None:
        ans = outcome.answer
        display = ans.display if hasattr(ans, "display") else ans.get("display", str(ans))
        attempts = ans.attempts if hasattr(ans, "attempts") else ans.get("attempts", 0)
        print(f"answer:  {display} ({attempts} attempts)")
    else:
        print("answer:  None")

    # Verify the receipt
    receipt = outcome.receipt
    if receipt is not None:
        from crosscheck.config import bundled_receipt_public_key
        from crosscheck.receipts import verify_receipt

        key = settings.receipt_key or bundled_receipt_public_key()
        checks = verify_receipt(receipt, demo_dataset(), key=key)
        verified = all(check.ok for check in checks)
        print(f"verified: {verified}")
        print(f"receipt: {receipt.receipt_hash}")
        for check in checks:
            print(f"  check: {check.name} {'OK' if check.ok else 'FAIL'}: {check.detail}")
    else:
        print("verified: No receipt available")
        print(f"escalation: {outcome.escalation}")
        print(f"failure: {outcome.failure}")

    # Write a temporary audit report
    report_path = args.report or os.path.join(
        tempfile.gettempdir(),
        f"crosscheck_report_{outcome.run_id}.html",
    )
    from crosscheck.bundle import render_report_html, verification_command

    try:
        report_html = (
            render_report_html(receipt, verification_command(receipt))
            if receipt
            else "No receipt to report"
        )
        report_written = Path(report_path).write_text(report_html, encoding="utf-8")
        print(f"report written to: {report_written}")
    except Exception as exc:
        print(f"note: could not write report: {exc}", file=sys.stderr)

    # Return non-zero if the answer is not verified
    if outcome.answer is None or outcome.answer.confidence != "verified":
        print("status: answer not verified", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())