# DuckDB pushdown backend

**Automatic by default.** When the optional `duckdb` dependency is installed (it
is part of `.[dev]`), the CLI and API materialize any dataset into a hash-keyed
database under `var/duckdb/<dataset_sha256>.duckdb` and execute the SQL method,
its table-read checks and challenge copies inside **read-only DuckDB** instead of
loading every table into Python and copying it into in-memory SQLite. Opt out
with `--sqlite` or `CROSSCHECK_AUTO_DUCKDB=0`. Set
`CROSSCHECK_DUCKDB=/path/to/warehouse.duckdb` to point at an existing warehouse
instead of materializing one.

```bash
# Build a DuckDB warehouse from any dataset the CLI can read (CSV/SQLite/DuckDB)
python - <<'PY'
import duckdb
from crosscheck.dataset import demo_dataset
ds = demo_dataset(n_orders=50_000)
con = duckdb.connect("var/warehouse.duckdb")
for table, rows in ds.tables.items():
    cols = ds.columns_for(table)
    definitions = ", ".join(f'"{c}" VARCHAR' for c in cols)
    con.execute(f'CREATE TABLE "{table}" ({definitions})')
    con.executemany(f'INSERT INTO "{table}" VALUES ({", ".join("?" for _ in cols)})',
                    [tuple(r.get(c) for c in cols) for r in rows])
con.close()
PY

CROSSCHECK_DUCKDB=var/warehouse.duckdb crosscheck run "What was net revenue in Q3 for enterprise customers?"
CROSSCHECK_DUCKDB=var/warehouse.duckdb crosscheck verify --receipt var/receipt.json
```

## What is pushed down

- **Table-read check:** DuckDB's own `EXPLAIN` logical plan (with
  `explain_output = 'all'`) resolves table scans; comments and string literals
  cannot satisfy it.
- **Statement allowlist and read-only access:** `SELECT`/`WITH` only, no writes,
  no `ATTACH`, `PRAGMA`, or extensions, `read_only=True`, and
  `SET enable_external_access = false`; row and wall-time limits.
- **Derivation challenge copies:** each probe builds fresh randomized 2-3x
  tables as DuckDB `TEMP` tables with one shared collision-free entity-key remap
  (`offset` + `copy_idx`) across every table, so joins stay consistent while
  measures and filter-group counts all move; the *unmodified* SQL runs against
  them and temp tables are dropped in `finally`. The same backend is used for
  `crosscheck verify` (`tests/test_duckdb_backend.py` covers join consistency).

`tests/test_duckdb_backend.py` verifies read-only enforcement, comment-only
rejection, canned-SQL rejection, and a full disputed run plus receipt check.

## Measured cost (50,000 orders, 188,656 rows, one disputed run)

Reproduce with `scripts/duckdb_bench.py --mode prepare|duckdb|sqlite`:

| Mode | Run (ms) | Peak RSS (MB) |
| --- | ---: | ---: |
| In-memory SQLite | 31,131 | 457 |
| DuckDB pushdown + streaming recompute | 3,128 | 338 |

These are the measured results stored in `docs/benchmark-latest.json`, produced by
`crosscheck benchmark --orders 50000` (each backend in its own subprocess, identical
answer `7,012,448.57`, both receipts verified). Run time varies with machine load;
an earlier quiet-machine run of `scripts/duckdb_bench.py` measured 13,972 ms vs
2,175 ms. In both runs DuckDB is several times faster and uses less peak RSS. For the four built-in metrics,
`src/crosscheck/duckdb_recompute.py` computes the independent row-level value
inside DuckDB with SQL aggregation - so challenge copies need no Python
snapshot and memory no longer scales with 2-3x row clones. One snapshot is
still materialised on the baseline to hash the recompute artifact, and custom
declared metrics still use their Python `independent` row walk. Reproduce the table with one command in separate processes (measured run time,
peak RSS and receipt verification for each backend):

```bash
.venv/bin/crosscheck benchmark --orders 50000 --out docs/benchmark-latest.json
# add --postgres-dsn postgresql:///... to include a live PostgreSQL run
```

DuckDB is used automatically whenever the dependency is importable and neither
Postgres is configured nor `--sqlite` / `CROSSCHECK_AUTO_DUCKDB=0` is set. On a
dev-only install (`pip install -e ".[dev]"`) DuckDB is present; a minimal install
(`pip install -e .`) without the optional dependency falls back to SQLite
transparently.
