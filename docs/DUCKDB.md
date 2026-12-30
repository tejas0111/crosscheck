# DuckDB pushdown backend

**DuckDB is a core dependency.** A plain `pip install .` includes it; no extra and no
environment opt-in are needed. By default, the CLI and API materialize the dataset into
a hash-keyed database under `<CROSSCHECK_DATA_DIR>/duckdb/<dataset_sha256>.duckdb` (by
default `var/duckdb/...`) and execute the SQL method, its table-read checks and challenge
copies inside **read-only DuckDB** instead of loading every table into Python and copying
it into in-memory SQLite.

**Default vs fallback trade-off:**

| Path | How to select | Trade-off |
| --- | --- | --- |
| DuckDB auto-materialized cache (**default**) | plain install; no env needed | writes a hash-keyed cache file under the data dir, then reads it read-only; in the 50k-order measurement below, **3,128 ms / 338 MB** vs **31,131 ms / 457 MB** for in-memory SQLite |
| In-memory SQLite (opt-out/fallback) | `--sqlite` on the CLI or `CROSSCHECK_AUTO_DUCKDB=0`; also automatic if DuckDB cannot be imported | no DuckDB cache file, but slower and higher peak RSS on the measured 50k run |
| Existing DuckDB warehouse | `CROSSCHECK_DUCKDB=/path/to/warehouse.duckdb` | points at an existing warehouse instead of materializing one |
| PostgreSQL (**production path**) | `CROSSCHECK_POSTGRES_DSN` plus the `postgres` extra | takes precedence over automatic DuckDB when set; see [`POSTGRES.md`](POSTGRES.md) |

The backend choice is independent of the model path: these SQL/recompute checks work
under the zero-key offline policy as well as with an online model gateway. Measured run
times vary with machine load (see the earlier quiet-machine numbers below); do not compare
absolute milliseconds across separate benchmark runs.

```bash
# Build a typed DuckDB warehouse from any dataset the CLI can read
mkdir -p var
python - <<'PY'
from crosscheck.dataset import demo_dataset
from crosscheck.duckdb_export import write_duckdb

write_duckdb(demo_dataset(n_orders=50_000), "var/warehouse.duckdb")
PY

CROSSCHECK_DUCKDB=var/warehouse.duckdb crosscheck run \
  "What was net revenue in Q3 for enterprise customers?" --json > var/receipt.json
CROSSCHECK_DUCKDB=var/warehouse.duckdb crosscheck verify var/receipt.json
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
answer `7,012,448.57`, both receipts verified). A separate, smaller-dataset protocol
benchmark in [`BENCHMARK.md`](BENCHMARK.md) measured **11 ms median** per metric
(10/10 verified, offline policy, concurrency 8: **42.1 runs/s**, 0.19 s wall for 8
runs); it measures the protocol without the 50k-order warehouse. The table in
[`POSTGRES.md`](POSTGRES.md) comes from a different run and machine load
(SQLite 18,400 ms, PostgreSQL 17,467 ms, DuckDB 2,175 ms), so compare within a table,
not across runs. Building the 50k warehouse with
`write_duckdb` measured **1.21 s** on 2026-12-26 after switching from per-row
inserts to temporary CSV loading with explicit column types (previously
minutes at 50k orders). Run time varies with machine load;
an earlier quiet-machine run of `scripts/duckdb_bench.py` measured 13,972 ms vs
2,175 ms. In both runs DuckDB is several times faster and uses less peak RSS. For the five built-in metrics,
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

The optional [PostgreSQL backend](POSTGRES.md) (production path, requires the `postgres`
extra and `CROSSCHECK_POSTGRES_DSN`) takes precedence over automatic DuckDB
materialization when configured.
