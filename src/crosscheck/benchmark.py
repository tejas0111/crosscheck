"""Reproducible, measured backend comparison for one full disputed run.

Each mode runs in its own process so peak RSS is honest, and the same generated
dataset and question are used for every mode. The reported numbers are measured
here, never estimated:

    crosscheck benchmark --orders 50000 --out docs/benchmark-latest.json
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .config import Settings
from .dataset import demo_dataset
from .duckdb_export import write_duckdb
from .events import EventStore
from .orchestrator import Orchestrator
from .receipts import verify_receipt
from .store import RunStore

QUESTION = "What was net revenue in Q3 for enterprise customers?"


def _measure(mode: str, orders: int, duckdb_path: str, postgres_dsn: str) -> dict[str, Any]:
    """Run one mode in a fresh process; return measured latency, RSS and verification."""
    # Automatic DuckDB materialization would mask the SQLite baseline.
    os.environ["CROSSCHECK_AUTO_DUCKDB"] = "0"
    dataset = demo_dataset(n_orders=orders)
    settings = Settings(
        duckdb_path=duckdb_path if mode == "duckdb" else "",
        postgres_dsn=postgres_dsn if mode == "postgres" else "",
    )
    sql_sandbox: Any = None
    if mode == "duckdb":
        write_duckdb(dataset, duckdb_path)
        from .duckdb_backend import DuckDBBackend

        sql_sandbox = DuckDBBackend(duckdb_path)
        basis = sql_sandbox.snapshot()
    elif mode == "postgres":
        basis = settings.load_postgres_snapshot() or dataset
    else:
        basis = dataset
    events, runs = EventStore(), RunStore()
    started = time.monotonic()
    outcome = Orchestrator(settings, events, runs).start(QUESTION, basis, pace_ms=0)
    elapsed_ms = (time.monotonic() - started) * 1000
    rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    receipt = outcome.receipt
    verified = bool(
        receipt
        and all(
            c.ok
            for c in verify_receipt(
                receipt,
                basis,
                events=events,
                sql_sandbox=sql_sandbox,
                tolerance=settings.tolerance_policy(),
            )
        )
    )
    if sql_sandbox is not None:
        sql_sandbox.close()
    return {
        "mode": mode,
        "orders": orders,
        "status": outcome.status.value,
        "answer": outcome.answer.value if outcome.answer else None,
        "run_ms": round(elapsed_ms, 1),
        "peak_rss_mb": round(rss_mb, 1),
        "receipt_verified": verified,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", type=int, default=5_000)
    parser.add_argument("--out", default="")
    parser.add_argument("--postgres-dsn", default="")
    parser.add_argument("--only", default="")
    parser.add_argument("--child", default="")
    parser.add_argument("--duckdb-path", default="")
    args = parser.parse_args(argv)
    modes_all = {"sqlite", "duckdb", "postgres"}
    if (args.only and args.only not in modes_all) or (args.child and args.child not in modes_all):
        parser.error("--only/--child must be sqlite, duckdb or postgres")

    if args.child:
        result = _measure(
            args.child, args.orders, args.duckdb_path, args.postgres_dsn
        )
        print(json.dumps(result))
        return 0 if result["status"] == "COMPLETED" and result["receipt_verified"] else 1

    modes = [args.only] if args.only else [
        m for m in ("sqlite", "duckdb", "postgres") if m != "postgres" or args.postgres_dsn
    ]
    duckdb_path = args.duckdb_path or "/tmp/opencode/bench-crosscheck.duckdb"
    results: list[dict[str, Any]] = []
    for mode in modes:
        cmd = [
            sys.executable, "-m", "crosscheck.benchmark",
            "--child", mode, "--orders", str(args.orders),
            "--duckdb-path", duckdb_path,
        ]
        if args.postgres_dsn:
            cmd += ["--postgres-dsn", args.postgres_dsn]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        try:
            results.append(json.loads(proc.stdout.strip().splitlines()[-1]))
        except (IndexError, ValueError):
            print(f"mode={mode} FAILED: {proc.stderr.strip()[-500:]}", file=sys.stderr)
            return 1
    dataset = demo_dataset(n_orders=args.orders)
    report = {
        "question": QUESTION,
        "orders": args.orders,
        "dataset_sha256": dataset.sha256(),
        "results": results,
    }
    print(
        f"{'mode':<10} {'run_ms':>10} {'peak_rss_mb':>12} {'answer':>14} {'verified':>9}"
    )
    for row in results:
        print(
            f"{row['mode']:<10} {row['run_ms']:>10.1f} {row['peak_rss_mb']:>12.1f} "
            f"{(row['answer'] if row['answer'] is not None else 'n/a'):>14.2f} "
            f"{str(row['receipt_verified']):>9}"
        )
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2) + "\n")
        print(f"wrote {args.out}")
    answers = {r["answer"] for r in results}
    ok = bool(results) and all(
        r["status"] == "COMPLETED" and r["receipt_verified"] for r in results
    )
    return 0 if ok and len(answers) == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
