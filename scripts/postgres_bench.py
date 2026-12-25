#!/usr/bin/env python3
"""Benchmark one full disputed run with PostgreSQL pushdown vs in-memory SQLite.

    python scripts/postgres_load.py --dsn postgresql:///crosscheck_test --orders 50000
    python scripts/postgres_bench.py --dsn postgresql:///crosscheck_test
"""

from __future__ import annotations

import argparse
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from crosscheck.config import Settings  # noqa: E402
from crosscheck.dataset import demo_dataset  # noqa: E402
from crosscheck.events import EventStore  # noqa: E402
from crosscheck.orchestrator import Orchestrator  # noqa: E402
from crosscheck.store import RunStore  # noqa: E402

QUESTION = "What was net revenue in Q3 for enterprise customers?"


def measure(settings: Settings, orders: int) -> tuple[str, float, float]:
    t0 = time.monotonic()
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(
        QUESTION, demo_dataset(n_orders=orders), pace_ms=0
    )
    elapsed = (time.monotonic() - t0) * 1000
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    return outcome.status.value, elapsed, rss


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default="postgresql:///crosscheck_test")
    parser.add_argument("--mode", choices=["postgres", "sqlite"], default="postgres")
    parser.add_argument("--orders", type=int, default=50_000)
    args = parser.parse_args()
    settings = Settings(
        postgres_dsn=args.dsn if args.mode == "postgres" else "",
        data_dir="/data/tmp/opencode/pg-bench-var",
    )
    status, elapsed, rss = measure(settings, args.orders)
    print(f"mode={args.mode} status={status} run_ms={elapsed:.0f} peak_rss_mb={rss:.0f}")
    return 0 if status == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
