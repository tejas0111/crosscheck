#!/usr/bin/env python3
"""Run a complete external-oracle path with the clearly labelled demo fixture.

This exercises the same code path a real operator uses when pointing
``CROSSCHECK_ORACLE_DATASET`` at a separately produced ledger/warehouse extract:

* run with ``require_oracle=True`` against the fixture;
* accept only because the independent row-level recompute agrees;
* seal ``assurance: independent-source`` and ``oracle_sha256`` in the receipt;
* re-verify the receipt against the oracle.

The fixture produced by ``scripts/make_demo_oracle.py`` is a reformatted copy of the
shipped seed data (plumbing fixture, NOT a real external ledger).
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTION = "What was net revenue in Q3 for enterprise customers?"


def main() -> int:
    from crosscheck.config import Settings
    from crosscheck.dataset import demo_dataset
    from crosscheck.events import EventStore
    from crosscheck.models import RunStatus
    from crosscheck.orchestrator import Orchestrator
    from crosscheck.receipts import verify_receipt
    from crosscheck.store import RunStore

    with tempfile.TemporaryDirectory(prefix="crosscheck-oracle-") as tmp:
        root = Path(tmp)
        oracle_dir = root / "oracle"
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/make_demo_oracle.py"), str(oracle_dir)],
            check=True,
        )
        settings = Settings(
            data_dir=str(root / "var"),
            oracle_dataset=str(oracle_dir),
            require_oracle=True,
        )
        events, runs = EventStore(), RunStore()
        dataset = demo_dataset()
        outcome = Orchestrator(settings, events, runs).start(QUESTION, dataset, pace_ms=0)
        if outcome.status is not RunStatus.COMPLETED or outcome.receipt is None:
            print(f"oracle demo did not complete: {outcome.status}", file=sys.stderr)
            return 1
        receipt = outcome.receipt
        oracle = settings.load_oracle()
        checks = verify_receipt(
            receipt,
            dataset,
            oracle=oracle,
            require_oracle=True,
        )
        if not all(c.ok for c in checks):
            for check in checks:
                if not check.ok:
                    print(f"FAIL {check.name}: {check.detail}", file=sys.stderr)
            return 1
        oracle_sha = oracle.sha256() if oracle is not None else ""
        print(f"answer: {receipt.answer.display}")
        print(f"assurance: {receipt.assurance}")
        print(f"oracle_sha256: {receipt.oracle_sha256}")
        print(f"oracle agrees: {bool(oracle_sha and receipt.oracle_sha256 == oracle_sha)}")
        print(f"checks: {len(checks)}/{len(checks)} passed")
        print("RECEIPT VERIFIED (oracle fixture: reformatted demo extract, not a real ledger)")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
