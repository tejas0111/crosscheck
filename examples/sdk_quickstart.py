#!/usr/bin/env python3
"""The smallest useful Crosscheck program.

    crosscheck serve --port 8000        # in another terminal
    python examples/sdk_quickstart.py

Compare two quarters and replay both receipts before printing the change.
"""

from __future__ import annotations

from crosscheck.client import Client

QUESTION = "How much did net revenue change from Q2 to Q3 for enterprise customers?"


def main() -> int:
    with Client("http://localhost:8000") as cc:
        print("dataset:", cc.health()["dataset"])
        result = cc.ask(QUESTION)
        print("run:    ", result.run_id)
        print("status: ", result.status)
        comparison = result.comparison
        if comparison is None:
            print(result.escalation or result.failure or "No comparison published")
            return 2
        receipts = [cc.receipt(part["run_id"]) for part in comparison["parts"]]
        checks = cc.verify_many(receipts)
        print(f"receipts: {checks['verified']}/{checks['count']} verified")
        if not checks["ok"]:
            return 1
        start, end = comparison["labels"]
        print(f"{start} to {end}: ${comparison['delta']:,.2f}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
