# CLI Reference

Crosscheck command-line interface reference. All subcommands are accessed via:

```
crosscheck <subcommand> [options]
```

or from the Python module:

```
PYTHONPATH=src python3 -m crosscheck.cli <subcommand> [options]
```

Global environment variables are noted where applicable.

## Installation

```bash
pip install --break-system-packages -e /path/to/crosscheck   # installs `crosscheck` entry point
```

Or use the module directly:

```bash
PYTHONPATH=src python3 -m crosscheck.cli ...
```

## Global Environment Variables

| Variable | Default | Description |
|---|---|---|
| `CROSSCHECK_DB` | `crosscheck.db` | SQLite database path for runs/events |
| `CROSSCHECK_WORKSPACE` | *derived from cwd* | Workspace namespace prefix for state files |
| `CROSSCHECK_DATA_DIR` | `var` | Root directory for dataset snapshots |
| `CROSSCHECK_API_TOKEN` | *(unset)* | Bearer token for API auth; protects mutation endpoints |
| `CROSSCHECK_READ_TOKEN` | *(unset)* | Read-only token; grants scopes:null (all datasets visible) |
| `CROSSCHECK_MODEL_NAME` | `gpt-4o-mini` | Model name for online agents |
| `CROSSCHECK_MODEL_BASE_URL` | *(unset)* | OpenAI-compatible endpoint base URL |
| `CROSSCHECK_ORACLE_DATASET` | *(unset)* | Default oracle dataset name |
| `CROSSCHECK_ORACLE_PG_DSN` | *(unset)* | PostgreSQL DSN for oracle |
| `CROSSCHECK_REQUIRE_ORACLE` | `false` | Fail closed if no oracle is configured |
| `CROSSCHECK_TOLERANCE_POLICY` | *see code* | Tolerance policy for verification |
| `CROSSCHECK_RECONCILIATION_TOTALS` | *file* | Path to reconciliation totals JSON |
| `CROSSCHECK_MAX_STREAMS` | `1` | Max concurrent SSE event streams per client |
| `CROSSCHECK_RATE_LIMIT` | `60` | Rate limit per minute for API calls |

---

## Subcommands

### `run`

Run the verification protocol on a natural-language question.

```
crosscheck run [-h] [--dataset DATASET] [--pace-ms PACE_MS] [--json]
               [--db DB] [--workspace WORKSPACE]
               [--postgres-dsn POSTGRES_DSN] [--duckdb DUCKDB]
               [--sqlite] [--oracle-pg-dsn ORACLE_PG_DSN]
               [--require-oracle] question
```

| Option | Description |
|---|---|
| `question` | (positional) The question to verify |
| `--dataset` | Dataset name to use (default: `demo`) |
| `--pace-ms` | artificial delay between model steps (ms); `0` = no delay |
| `--json` | Print the receipt as JSON after the run completes |
| `--db` | Path to SQLite database (overrides `CROSSCHECK_DB`) |
| `--workspace` | Workspace namespace (overrides `CROSSCHECK_WORKSPACE`; use `-w ""` to reset) |
| `--postgres-dsn` | Live PostgreSQL warehouse DSN |
| `--duckdb` | DuckDB warehouse file path (auto-resolved by default) |
| `--sqlite` | Force SQLite backend even if DuckDB/Postgres available |
| `--oracle-pg-dsn` | Separate PostgreSQL oracle DSN |
| `--require-oracle` | Fail closed if no oracle is available |

**Exit codes:** `0` = run completed, `1` = error (missing question, oracle failure, etc.)

---

### `verify`

Re-execute a receipt and check it against its data source.

```
crosscheck verify [-h] [--json] [--dataset DATASET] [--db DB]
                  [--workspace WORKSPACE]
                  [--postgres-dsn POSTGRES_DSN] [--duckdb DUCKDB]
                  [--sqlite] [--oracle-pg-dsn ORACLE_PG_DSN]
                  [--require-oracle] receipt
```

| Option | Description |
|---|---|
| `receipt` | (positional) Path to a `.json` receipt file |
| `--json` | Print verification results as JSON |
| `--dataset` | Fallback dataset if the receipt's dataset hash doesn't match any snapshot |
| `--db`, `--workspace`, `--postgres-dsn`, `--duckdb`, `--sqlite`, `--oracle-pg-dsn`, `--require-oracle` | Same as `run` |

**Exit codes:** `0` = receipt verifies OK, `1` = verification failed (checks have `ok: false`), `2` = receipt not found / invalid format

---

### `verify-all`

Re-verify stored receipts against their snapshots.

```
crosscheck verify-all [-h] [--db DB] [--data-dir DATA_DIR] [--dataset DATASET]
                      [--limit LIMIT] [--json] [--workspace WORKSPACE]
                      [--postgres-dsn POSTGRES_DSN] [--duckdb DUCKDB]
                      [--sqlite] [--oracle-pg-dsn ORACLE_PG_DSN]
                      [--require-oracle]
```

| Option | Description |
|---|---|
| `--db` | Run database (overrides `CROSSCHECK_DB`) |
| `--data-dir` | Snapshot root directory (overrides `CROSSCHECK_DATA_DIR`) |
| `--dataset` | Fallback dataset if snapshot hash doesn't match |
| `--limit` | Max recent runs to verify (default: `1000`) |
| `--json` | Print results as JSON |
| `--workspace`, `--postgres-dsn`, `--duckdb`, `--sqlite`, `--oracle-pg-dsn`, `--require-oracle` | Same as `run` |

**Exit codes:** `0` = all receipts verified, `1` = some receipts failed verification

---

### `verify-chain`

Check the event log's hash chain for one or all stored runs.

```
crosscheck verify-chain [-h] [--db DB] [--limit LIMIT] [--workspace WORKSPACE]
                        [run_id]
```

| Option | Description |
|---|---|
| `run_id` | (optional) Single run ID; if omitted, checks every stored run |
| `--db`, `--limit`, `--workspace` | Same as `verify-all` |

**Exit codes:** `0` = all event chains valid, `1` = at least one chain broken

---

### `export-training`

Export adjudicated disputes as JSONL for training.

```
crosscheck export-training [-h] [--db DB] [--out OUT] [--limit LIMIT]
                           [--workspace WORKSPACE]
```

| Option | Description |
|---|---|
| `--db` | Run database |
| `--out` | Output JSONL file path (default: `stdout`) |
| `--limit` | Max number of disputes to export |
| `--workspace` | Workspace namespace |

---

### `resume`

Continue a crashed run from its event log.

```
crosscheck resume [-h] [--db DB] [--dataset DATASET] [--workspace WORKSPACE] run_id
```

| Option | Description |
|---|---|
| `run_id` | (positional) The run to resume |
| `--db`, `--dataset`, `--workspace` | Same as `run` |

**Exit codes:** `0` = resume initiated, `1` = run already finished or already resuming

---

### `compact`

Checkpoint the WAL and vacuum the database.

```
crosscheck compact [-h] [--db DB] [--workspace WORKSPACE]
```

| Option | Description |
|---|---|
| `--db` | Database path (overrides `CROSSCHECK_DB`) |
| `--workspace` | Workspace namespace |

---

### `list`

List stored runs.

```
crosscheck list [-h] [--db DB] [--limit LIMIT] [--workspace WORKSPACE]
```

| Option | Description |
|---|---|
| `--db` | Database path |
| `--limit` | Max runs to show (default: `20`) |
| `--workspace` | Workspace namespace |

**Output:** One line per run: `run_id status dataset question_summary`

---

### `show`

Show one run and its transcript.

```
crosscheck show [-h] [--db DB] [--workspace WORKSPACE] run_id
```

| Option | Description |
|---|---|
| `run_id` | (positional) The run to show |
| `--db`, `--workspace` | Same as `run` |

**Output:** Full run detail including events, receipt, and answer transcript.

---

### `report`

Render a run's HTML audit report.

```
crosscheck report [-h] [--db DB] [--out OUT] [--workspace WORKSPACE] run_id
```

| Option | Description |
|---|---|
| `run_id` | (positional) The run to render |
| `--db` | Database path |
| `--out` | Write HTML to this file; default writes to stdout |
| `--workspace` | Workspace namespace |

**Exit codes:** `0` = report rendered, `1` = run not found

---

### `prune`

Delete old runs, events, artifacts, and receipts.

```
crosscheck prune [-h] [--db DB] [--keep KEEP] [--limit LIMIT] [--dry-run]
                 [--workspace WORKSPACE]
```

| Option | Description |
|---|---|
| `--db` | Database path |
| `--keep` | How many of the newest runs to keep (default: `100`) |
| `--limit` | How many runs to consider for pruning (default: all) |
| `--dry-run` | Show what would be deleted without actually deleting |
| `--workspace` | Workspace namespace |

**Exit codes:** `0` = prune completed, `1` = error

---

### `benchmark`

Measure SQLite vs DuckDB vs Postgres performance.

```
crosscheck benchmark [-h] [--orders ORDERS] [--out OUT]
                      [--postgres-dsn POSTGRES_DSN]
                      [--only {sqlite,duckdb,postgres}]
                      [--child {sqlite,duckdb,postgres}]
                      [--duckdb-path DUCKDB_PATH] [--workspace WORKSPACE]
```

| Option | Description |
|---|---|
| `--orders` | Number of benchmark orders (default varies by backend) |
| `--out` | Write measured JSON report to this file |
| `--postgres-dsn` | Include a live PostgreSQL run |
| `--only` | Only run selected backends (`sqlite` \| `duckdb` \| `postgres`) |
| `--child` | Run only the selected child backend |
| `--duckdb-path` | Path to DuckDB file for benchmarks |
| `--workspace` | Workspace namespace |

**Exit codes:** `0` = benchmark completed and report written, `1` = benchmark error

---

### `mcp`

Run the MCP (Model-Context-Protocol) server on stdio.

```
crosscheck mcp [-h] [--workspace WORKSPACE]
```

| Option | Description |
|---|---|
| `--workspace` | Workspace namespace |

---

### `serve`

Serve the web app and API.

```
crosscheck serve [-h] [--port PORT] [--host HOST] [--log-format {text,json}]
                 [--workspace WORKSPACE]
```

| Option | Description |
|---|---|
| `--port` | Port to listen on (default: `8000`) |
| `--host` | Host bind address (default: `0.0.0.0`) |
| `--log-format` | `text` or `json` (default: `text`) |
| `--workspace` | Workspace namespace |

**The service listens on `0.0.0.0:{port}`, stores state in the SQLite DB, and serves the**
**API at `/api/*` and static HTML at `/`.**

**Exit codes:** `0` = server started, `1` = port already in use or configuration error

---

## CLI Cross-links to existing docs

- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Docker/Railway deployment, env vars
- [`REPRODUCE.md`](REPRODUCE.md) — snapshots, WAL, reproducibility
- [`JUDGE_PACK.md`](JUDGE_PACK.md) — oracle and refusal logic
- [`FAQ.md`](FAQ.md) — CLI and API FAQ
- [`sdk.md`](sdk.md) — Python client alternative to CLI
- [`mcp.md`](mcp.md) — MCP server protocol details
