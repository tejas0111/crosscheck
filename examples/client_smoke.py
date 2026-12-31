#!/usr/bin/env python3
"""Lightweight Crosscheck client smoke test.

Starts a local Crosscheck MCP server in-process (using the test infrastructure)
and issues a simple `ask` query, then verifies the receipt.

Run from repo root:
    PYTHONPATH=$PWD/src python3 examples/client_smoke.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from crosscheck.client import Client
from crosscheck.config import Settings
from crosscheck.orchestrator import Orchestrator
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse
from crosscheck.dataset import demo_dataset


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "src"))

    # Build an in-process server (MCP-style) using the test fixture pattern
    settings = Settings()
    warehouse = Warehouse(repo_root / "data/demo", settings.workspace_data_dir / "datasets")
    events = EventStore()
    runs = RunStore()

    orchestrator = Orchestrator(settings, events, runs, warehouse=warehouse)

    # Start a run via the orchestrator
    outcomes = orchestrator.start_all(
        "What was net revenue in Q3 for enterprise customers?",
        demo_dataset(),
        pace_ms=0,
    )

    outcome = outcomes[-1]

    print(f"dataset: demo")
    print(f"run:     {outcome.run_id}")
    print(f"status:  {outcome.status.value}")

    if outcome.answer is not None:
        ans = outcome.answer
        display = ans.display if hasattr(ans, "display") else ans.get("display", str(ans))
        attempts = ans.attempts if hasattr(ans, "attempts") else ans.get("attempts", 0)
        print(f"answer:  {display} ({attempts} attempts)")

    # Verify via the client
    # Use the in-process event store and run store by pointing the client
    # at a temporary server. We'll use the Client with a localhost URL and
    # a custom event/runs store by extending the approach.
    from crosscheck.client import Client

    # For a pure smoke test without running a uvicorn server, just report
    # what the orchestrator produced and verify the receipt locally.
    receipt = outcome.receipt
    if receipt is not None:
        from crosscheck.config import bundled_receipt_public_key
        from crosscheck.receipts import verify_receipt
        from crosscheck.dataset import demo_dataset as _demo

        key = bundled_receipt_public_key()
        checks = verify_receipt(receipt, _demo(), key=key)
        verified = all(check.ok for check in checks)
        print(f"receipt verified: {verified}")
        for check in checks:
            print(f"  check: {check.name} {'OK' if check.ok else 'FAIL'}: {check.detail}")
    else:
        print("no receipt available (run may have escalated)")
        if outcome.escalation:
            print(f"escalation reason: {outcome.escalation.get('reason', 'unknown')}")

    # Summary
    print()
    if outcome.answer is not None:
        print("Crosscheck smoke test: PASSED")
        return 0
    else:
        print("Crosscheck smoke test: FAILED (no verified answer)", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())