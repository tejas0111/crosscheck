#!/usr/bin/env python3
"""Load a Crosscheck Dataset into a PostgreSQL database for pushdown runs.

    python scripts/postgres_load.py --dsn postgresql:///crosscheck_test --orders 620
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import psycopg

from crosscheck.dataset import Dataset, demo_dataset


def load(dsn: str, dataset: Dataset) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        for table in dataset.tables:
            conn.execute(f'DROP TABLE IF EXISTS public."{table}"')
            columns = dataset.columns_for(table)
            cols_sql = []
            for col in columns:
                values = [r.get(col) for r in dataset.tables[table] if r.get(col) is not None]
                if values and all(
                    isinstance(v, (int, float)) and not isinstance(v, bool) for v in values
                ):
                    dtype = "NUMERIC"
                else:
                    dtype = "TEXT"
                cols_sql.append(f'"{col}" {dtype}')
            conn.execute(f'CREATE TABLE public."{table}" ({", ".join(cols_sql)})')
            if dataset.tables[table]:
                with conn.cursor() as cur:
                    cur.executemany(
                        f'INSERT INTO public."{table}" VALUES ('
                        + ", ".join(["%s"] * len(columns))
                        + ")",
                        [tuple(r.get(c) for c in columns) for r in dataset.tables[table]],
                    )
            for col in ("order_id", "account_id", "segment", "created_at", "effective_at"):
                if col in columns:
                    conn.execute(f'CREATE INDEX ON public."{table}" ("{col}")')
            conn.execute(f'ANALYZE public."{table}"')


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default="postgresql:///crosscheck_test")
    parser.add_argument("--orders", type=int, default=620)
    args = parser.parse_args()
    dataset = demo_dataset(n_orders=args.orders)
    load(args.dsn, dataset)
    print(f"loaded {args.orders} orders into {args.dsn}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
