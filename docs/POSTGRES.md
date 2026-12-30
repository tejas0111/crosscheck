# PostgreSQL pushdown backend

**This is the production/warehouse analytics path, not the default.** A plain install
uses DuckDB by default (`--sqlite` or `CROSSCHECK_AUTO_DUCKDB=0` opts out to in-memory
SQLite); PostgreSQL requires the `postgres` extra and
`CROSSCHECK_POSTGRES_DSN=postgresql://...`. When the DSN is set it takes precedence over
automatic DuckDB materialization. The SQLite file used for runs/events/receipts is still
the application store; PostgreSQL replaces the analytics query backend only.

The SQL method, its randomized derivation challenge
copies, and the independent recompute for the built-in metrics all execute
inside PostgreSQL - challenge copies are `UNLOGGED` tables in a dedicated
`_cc_challenge` schema with indexes and `ANALYZE`, dropped in `finally`.

User SQL always executes inside a `BEGIN READ ONLY` transaction with
`statement_timeout`, plus the shared SELECT/WITH allowlist; the backend never
writes to `public` tables.

## Setup

```bash
pip install 'crosscheck[postgres]'
createdb crosscheck_warehouse
python scripts/postgres_load.py --dsn postgresql:///crosscheck_warehouse --orders 620
CROSSCHECK_POSTGRES_DSN=postgresql:///crosscheck_warehouse crosscheck run \
  "What was net revenue in Q3 for enterprise customers?" --json > receipt.json
CROSSCHECK_POSTGRES_DSN=postgresql:///crosscheck_warehouse crosscheck verify \
  receipt.json --dataset data/demo
```

With Docker Compose, `docker compose --profile postgres up -d` starts both
Crosscheck (image includes the `postgres`, `duckdb` and `signing` extras) and a
PostgreSQL 17 service; uncomment `CROSSCHECK_POSTGRES_DSN` in
`docker-compose.yml` after loading tables with `scripts/postgres_load.py`.

In production, connect with a role that has `SELECT` on the source tables and
permission to create/drop the `_cc_challenge` schema; the `data_directory` and
credentials never appear in receipts or event payloads. One streamed snapshot of
the PostgreSQL tables is read to bind the receipt's `dataset_sha256` and hash
the recompute artifact; per-probe Python copies are eliminated. Custom declared
metrics fall back to a streamed Python row walk on active tables.

## Measured cost (50,000 orders / 188,656 rows, one disputed run)

Reproduce with `scripts/postgres_load.py --orders 50000` followed by
`scripts/postgres_bench.py --mode postgres|sqlite --orders 50000`:

| Mode | Run (ms) | Peak RSS (MB) |
| --- | ---: | ---: |
| In-memory SQLite (`--sqlite` / `CROSSCHECK_AUTO_DUCKDB=0`) | 18,400 | 478 |
| PostgreSQL pushdown (`CROSSCHECK_POSTGRES_DSN`, this path) | 17,467 | 264 |
| DuckDB pushdown (default local file) | 2,175 | 304 |

This table is a separate machine run from the 50k-order measurement in
[`DUCKDB.md`](DUCKDB.md) (SQLite 31,131 ms / 457 MB, DuckDB 3,128 ms / 338 MB); run time
varies with machine load, so compare within one table rather than across documents. The
backend choice does not require a model key and works with the offline policy.

PostgreSQL cuts peak Python RSS by ~45% versus the SQLite path in this run while keeping
all challenge generation and independent recomputation server-side, at the cost
of ~3 s per challenge-schema build (2-3 probes plus acceptance and receipt
verification). `tests/test_postgres_backend.py` runs four integration tests
against a live database (`CROSSCHECK_TEST_PG_DSN`, default
`postgresql:///crosscheck_test`) and skips cleanly when PostgreSQL is absent.

The benchmark-only local test cluster uses `fsync=off` and `UNLOGGED` challenge
tables; do not copy those settings into a production database.
