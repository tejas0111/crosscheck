#!/usr/bin/env python3
"""Measure the protocol's cost as the warehouse grows.

The benchmark in `docs/BENCHMARK.md` uses the 620-order demo seed. This script
builds the same synthetic warehouse at several sizes, runs one full disputed
run at each, and records wall time and peak RSS - the numbers behind
`docs/SCALE.md`.

    python scripts/scale.py
"""

from __future__ import annotations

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
SIZES = (620, 5_000, 20_000, 50_000)


def main() -> int:
    print("| orders | rows | run (ms) | peak RSS (MB) | status |")
    print("| ---: | ---: | ---: | ---: | --- |")
    for n_orders in SIZES:
        dataset = demo_dataset(n_orders=n_orders)
        rows = sum(len(table) for table in dataset.tables.values())
        events, runs = EventStore(), RunStore()
        started = time.perf_counter()
        outcome = Orchestrator(Settings(), events, runs).start(QUESTION, dataset, pace_ms=0)
        elapsed = (time.perf_counter() - started) * 1000
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        print(
            f"| {n_orders:,} | {rows:,} | {elapsed:.0f} | {rss:.0f} | {outcome.status.value} |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
