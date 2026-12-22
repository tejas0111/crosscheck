#!/usr/bin/env python3
"""The smallest useful Crosscheck program.

    crosscheck serve --port 8000        # in another terminal
    python examples/sdk_quickstart.py

It asks a question, prints only the verified answer, and re-checks the receipt.
"""

from __future__ import annotations

from crosscheck.client import Client

QUESTION = "What was net revenue in Q3 for enterprise customers?"


def main() -> int:
    with Client("http://localhost:8000") as cc:
        print("dataset:", cc.health()["dataset"])
        result = cc.ask(QUESTION)
        print("run:    ", result.run_id)
        print("status: ", result.status)
        if result.answer is None:
            print("escalated - no answer is published")
            return 2
        print("answer: ", result.answer["display"], f"({result.answer['attempts']} attempts)")
        checks = cc.verify(result.run_id)
        print("receipt:", result.receipt_hash[:16], "verified" if checks["ok"] else "INVALID")
        return 0 if checks["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
