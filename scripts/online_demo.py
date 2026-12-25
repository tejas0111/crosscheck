"""Exercise Crosscheck's HTTP path with a scripted model simulation, not a real LLM."""

import argparse
import json
import sys

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.demo_gateway import QUESTION, scripted_server
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Write a JSON report to stdout")
    args = parser.parse_args()
    print(
        "SCRIPTED MODEL SIMULATION — not a real LLM", file=sys.stderr if args.json else sys.stdout
    )
    events, runs = EventStore(), RunStore()
    dataset = demo_dataset()
    with scripted_server() as server:
        settings = Settings(
            model_base_url=server.url,
            model_api_key="local-scripted",
            model_name="scripted",
            model_fallback="none",
        )
        outcome = Orchestrator(settings, events, runs).start(QUESTION, dataset, pace_ms=0)

    receipt = runs.get_receipt(outcome.run_id)
    if outcome.status is not RunStatus.COMPLETED or receipt is None:
        print(f"Demo failed: {outcome.status}", file=sys.stderr)
        return 1
    checks = verify_receipt(receipt, dataset, events=events)
    verified = all(c.ok for c in checks)
    kinds = [event.type for event in events.read(outcome.run_id)]
    if args.json:
        print(
            json.dumps(
                {
                    "scripted_simulation": True,
                    "server_url": server.url,
                    "model_mode": receipt.model_mode,
                    "question": QUESTION,
                    "answer": receipt.answer.value,
                    "events": kinds,
                    "checks": {c.name: c.ok for c in checks},
                    "verified": verified,
                }
            )
        )
    else:
        print(f"Server: {server.url}\nmodel_mode: {receipt.model_mode}")
        print(f"{QUESTION} ${receipt.answer.value:,.2f}")
        print("Events:", " -> ".join(kinds))
        for check in checks:
            print(check.line())
        print("Receipt verification:", "PASS" if verified else "FAIL")
    return 0 if verified and receipt.model_mode == "online" else 1


if __name__ == "__main__":
    raise SystemExit(main())
