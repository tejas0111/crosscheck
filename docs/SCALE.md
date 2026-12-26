# Scale

What the protocol costs as the warehouse grows. Measured with
`scripts/scale.py` on this sandbox (4 vCPU, 8 GB, offline policy - no model
key), one full disputed run per size (propose, challenge, dispute, ruling,
retry, accept).

| orders | rows | run (ms) | peak RSS (MB) | status |
| ---: | ---: | ---: | ---: | --- |
| 620 | 2,298 | 184 | 43 | COMPLETED |
| 5,000 | 18,759 | 1,319 | 81 | COMPLETED |
| 20,000 | 75,441 | 6,367 | 230 | COMPLETED |
| 50,000 | 188,656 | 13,676 | 438 | COMPLETED |

## How to read it

- Cost is close to linear in rows: roughly 0.27 ms per order, and peak RSS grows
  by about 2.3 KB per row, on one core.
- 50,000 orders (188,656 rows) complete in about 13.7 seconds with a 438 MB peak.
  The 620-order demo is 184 ms and 43 MB.
- These numbers are the timed `Orchestrator.start()` call, which includes the
  **challenge copies** for two value-moves probes at proposal and one
  independently bound challenge copy at acceptance. A separate
  `verify_receipt()` replay (another challenge copy) is **not** included in
  these timings; `crosscheck benchmark` likewise stops its timer before
  verifying the returned receipts. Each draws a fresh 64-bit seed, a random 2-3x row
  multiplication, a random numeric scale, and collision-free unmarked entity
  keys so no legitimate aggregate is falsely rejected and no canned query can
  fingerprint the challenge by a marker substring or a fixed row count. Before
  these probes the same 50k-order run took 2.1 s / 164 MB; with two value-moves
  probes the derivation guarantee currently costs roughly 6.5x time and 2.7x
  memory, which is why warehouse pushdown matters at scale.
- These numbers are the **offline policy**. A model-backed run adds the
  model's own latency and cost, which this environment cannot measure.
- The table above measures the in-memory SQLite path via `scripts/scale.py`.
  Current releases make **DuckDB a core dependency with automatic pushdown by
  default**: the CLI/API materialize the dataset into a hash-keyed read-only
  DuckDB file and run the SQL method, table-read checks and challenge copies
  there (opt out with `--sqlite` or `CROSSCHECK_AUTO_DUCKDB=0`). On 50,000
  orders, `crosscheck benchmark --orders 50000` measured 3.1 s / 338 MB on
  DuckDB versus 31.1 s / 457 MB on SQLite, identical verified answers
  (`docs/benchmark-latest.json`, `docs/DUCKDB.md`). Live PostgreSQL pushdown is
  available with `CROSSCHECK_POSTGRES_DSN` (`docs/POSTGRES.md`). What remains
  future work is connectors to cloud warehouses such as Snowflake/BigQuery.
- Peak RSS is for the process, so it includes the dataset build at each size.

Regenerate with `.venv/bin/python scripts/scale.py`; the numbers move with the
machine.
