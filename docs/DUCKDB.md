# DuckDB pushdown backend

Set `CROSSCHECK_DUCKDB=/path/to/warehouse.duckdb` to execute the SQL method and
its challenge copies inside a **read-only DuckDB database** instead of loading
every CSV table into Python and copying it into an in-memory SQLite database.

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
- **Derivation challenge copies:** each probe builds fresh randomized doubled
  tables as DuckDB `TEMP` tables (scaled numeric measures, consistent new entity
  keys) and runs the *unmodified* SQL against them; temp tables are dropped in
  `finally`. The same backend is used for `crosscheck verify`.

`tests/test_duckdb_backend.py` verifies read-only enforcement, comment-only
rejection, canned-SQL rejection, and a full disputed run plus receipt check.

## Measured cost (50,000 orders, 188,656 rows, one disputed run)

Reproduce with `scripts/duckdb_bench.py --mode prepare|duckdb|sqlite`:

| Mode | Run (ms) | Peak RSS (MB) |
| --- | ---: | ---: |
| In-memory SQLite (default) | 14,818 | 527 |
| DuckDB pushdown | 2,997 | 543 |

Pushdown is ~4.9x faster on this workload (with two derivation probes). Peak RSS is **higher**, not lower:
the independent Python recompute still streams a snapshot of the tables into
Python, and DuckDB holds its own buffers alongside it. True streaming
recomputation (no Python snapshot) is the next step; this backend is an opt-in
pushdown path, not a memory ceiling fix.
