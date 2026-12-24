#!/usr/bin/env python3
"""Compare the in-memory SQLite path with DuckDB pushdown on one disputed run.

Run each mode in its own process for an honest peak-RSS comparison:

    python scripts/duckdb_bench.py --mode sqlite --orders 50000
    python scripts/duckdb_bench.py --mode duckdb --orders 50000 --db var/bench.duckdb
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


def _write_duckdb(path: Path, dataset) -> None:
    import duckdb

    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    conn = duckdb.connect(str(path))
    try:
        for table, rows in dataset.tables.items():
            columns = dataset.columns_for(table)
            types = {}
            for c in columns:
                present = [r.get(c) for r in rows if r.get(c) is not None]
                types[c] = (
                    "INTEGER"
                    if present and all(isinstance(v, int) for v in present)
                    else "DOUBLE"
                    if present and all(isinstance(v, (int, float)) for v in present)
                    else "VARCHAR"
                )
            cols = ", ".join(f'"{c}" {types[c]}' for c in columns)
            conn.execute(f'CREATE TABLE "{table}" ({cols})')
            placeholders = ", ".join("?" for _ in columns)
            conn.executemany(
                f'INSERT INTO "{table}" VALUES ({placeholders})',
                [tuple(r.get(c) for c in columns) for r in rows],
            )
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("sqlite", "duckdb", "prepare"), required=True)
    parser.add_argument("--orders", type=int, default=50_000)
    parser.add_argument("--db", default="var/bench-duckdb.duckdb")
    args = parser.parse_args()

    settings = Settings(duckdb_path=args.db if args.mode == "duckdb" else "")
    if args.mode == "prepare":
        started_build = time.perf_counter()
        _write_duckdb(Path(args.db), demo_dataset(n_orders=args.orders))
        print(f"prepared {args.db} in {(time.perf_counter() - started_build) * 1000:.0f} ms")
        return 0

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(settings, events, runs)
    started = time.perf_counter()
    if args.mode == "duckdb":
        outcome = orchestrator.start_from_warehouse(QUESTION, "duckdb", pace_ms=0)
    else:
        outcome = orchestrator.start(
            QUESTION, demo_dataset(n_orders=args.orders), pace_ms=0
        )
    elapsed = (time.perf_counter() - started) * 1000
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(
        f"mode={args.mode} orders={args.orders:,} status={outcome.status.value} "
        f"run_ms={elapsed:.0f} peak_rss_mb={rss:.0f}"
    )
    return 0 if outcome.status.value == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
