#!/usr/bin/env python3
"""Export one real run to a static JSON file for the landing-page replay.

Reads the run database directly (no server needed) and writes
`web/assets/demo-run.json`, so the landing page can show the product with no
backend at all.

    python scripts/export_demo_run.py [--db crosscheck.db] [--out web/assets/demo-run.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from crosscheck.events import EventStore  # noqa: E402
from crosscheck.store import RunStore  # noqa: E402

KEEP = ("id", "question", "dataset", "status", "created_at")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="crosscheck.db")
    parser.add_argument("--out", default="web/assets/demo-run.json")
    parser.add_argument(
        "--question-contains",
        default="net revenue",
        help="pick the most recent run whose question contains this",
    )
    parser.add_argument("--run-id", default="", help="export this exact run id")
    args = parser.parse_args()

    runs, events = RunStore(args.db), EventStore(args.db)
    record = next(
        (
            r
            for r in runs.list_runs(limit=500)
            if (r["id"] == args.run_id if args.run_id else args.question_contains in r["question"])
        ),
        None,
    )
    if record is None:
        print(
            f"no matching run ({args.run_id or args.question_contains!r}) in {args.db}",
            file=sys.stderr,
        )
        return 1
    receipt = runs.get_receipt(record["id"])
    payload = {
        "run": {key: record[key] for key in KEEP},
        "events": [event.model_dump() for event in events.read(record["id"])],
        "receipt": receipt.model_dump() if receipt else None,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, sort_keys=True))
    print(f"wrote {out} ({out.stat().st_size:,} bytes) from run {record['id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
