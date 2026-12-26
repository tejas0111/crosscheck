# Deployment

Crosscheck is one stateless web process plus a SQLite file. There are no external
services, queues or model dependencies required.

## Requirements

- Docker + Compose, or Python 3.11+ and `uv`.
- ~200 MB disk for the image; the dataset and database are small (kilobytes to a few MB).
- No GPU. No API key unless you want model-backed agents.

## Docker Compose (recommended)

```bash
docker compose up --build -d
curl -s localhost:8000/api/health
```

The service listens on `0.0.0.0:8000`, stores state in the `crosscheck-data` volume at
`/data/crosscheck.db`, and has a container healthcheck against `/api/health`.

Stop / remove:

```bash
docker compose down          # keeps the volume
docker compose down -v       # deletes runs and receipts too
```

## Local process

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e .
.venv/bin/crosscheck serve --host 0.0.0.0 --port 8000
```

## Configuration

All settings are environment variables (see `.env.example`).

| Variable | Default | Notes |
| --- | --- | --- |
| `CROSSCHECK_DB` | `crosscheck.db` | SQLite file for runs, events, artifacts, receipts |
| `CROSSCHECK_DATASET` | `data/demo` | Seed dataset directory (CSV) |
| `CROSSCHECK_DATA_DIR` | `var` | Runtime state root: uploaded datasets (`datasets/`), snapshots (`snapshots/`), DuckDB cache (`duckdb/`), saved contracts (`metric_contracts.json`), runtime control totals (`reconciliation.json`). Docker Compose sets `/data` on the persistent volume |
| `CROSSCHECK_AUTO_DUCKDB` | `1` | Set to `0` to disable automatic DuckDB materialization |
| `CROSSCHECK_METRIC_CONTRACTS` | empty | JSON metric contracts to register (demo sets `config/metrics.example.json` for tickets-demo) |
| `CROSSCHECK_RECONCILIATION` | empty | JSON operator-supplied reconciliation/GL control totals; a mismatch vetoes publication, accepted receipts seal the applied `reconciliation_expected` total and verification re-checks it (the demo fixture in `config/reconciliation.example.json` is synthetic and labelled); runtime totals via `POST /api/reconciliation/totals` override per slice |
| `CROSSCHECK_DUCKDB` | empty | Existing DuckDB warehouse to open read-only |
| `CROSSCHECK_POSTGRES_DSN` | empty | Optional [PostgreSQL backend](POSTGRES.md) |
| `CROSSCHECK_WEB` | `web` | Static console/docs directory |
| `CROSSCHECK_MODEL_BASE_URL` | empty | Any OpenAI-compatible endpoint; empty = offline policy |
| `CROSSCHECK_MODEL_API_KEY` | empty | Never logged |
| `CROSSCHECK_MODEL` | `gpt-4o-mini` | Model name for the endpoint |
| `CROSSCHECK_MODEL_FALLBACK` | `none` | `none` fails closed (aborts the run on model failure); `policy` explicitly opts into the labelled offline-policy fallback |
| `CROSSCHECK_API_TOKEN` | empty | When set, every `/api` route requires `Authorization: Bearer <token>` (health stays public; SSE may use `?token=`) |
| `CROSSCHECK_RATE_LIMIT` | `120` | Mutations per client per minute |
| `CROSSCHECK_MAX_RETRIES` | `2` | Protocol retries before escalation |
| `CROSSCHECK_MAX_MODEL_CALLS` | `24` | Per run |
| `CROSSCHECK_MAX_TOOL_CALLS` | `24` | Per run |
| `CROSSCHECK_MAX_TOKENS` | `60000` | Per run |
| `CROSSCHECK_MAX_WALL_SECONDS` | `120` | Per run |

DuckDB is a core dependency. By default, the CLI and API materialize each dataset
under `CROSSCHECK_DATA_DIR/duckdb/<dataset_sha256>.duckdb` and open the file
read-only to run SQL and randomized challenge copies. Use `--sqlite` on the CLI
or set `CROSSCHECK_AUTO_DUCKDB=0` to opt out. If DuckDB cannot be imported,
automatic execution falls back to SQLite transparently.

## Team access

Set `CROSSCHECK_TOKENS` to comma- or semicolon-separated `label:role:token` or
`label:role:token@dataset1|dataset2` entries. Send only the token in the bearer header.

```sh
export CROSSCHECK_TOKENS="alice:admin:${ADMIN_TOKEN},bob:analyst:${ANALYST_TOKEN}@demo,carol:reader:${READER_TOKEN}@demo|demo-saas"
```

| Role | Permissions in the shared workspace |
| --- | --- |
| `reader` | Read all runs and datasets, verify receipts |
| `analyst` | Reader permissions plus start and resume runs |
| `admin` | All operations, including dataset uploads and deletions |

Omit the suffix or use `@*` for all datasets. Otherwise, list distinct dataset names
matching `[a-z0-9][a-z0-9_-]{1,40}`. The scope narrows the role: lists show only
allowed datasets and runs, and direct access to other datasets or runs returns 403.
Only unrestricted admins can create or delete datasets. `POST /api/verify` reports
a failed `dataset.scope` check for each out-of-scope receipt and continues the batch.

This is API access control within a shared workspace. Storage and the run database
are shared; health, stats and metrics still report workspace-wide information.

Use labels matching `[A-Za-z0-9_.-]{1,40}` and unique, nonempty bearer tokens
without whitespace or any of `:`, `@`, `|`, `,`, `;`. A nonempty list
overrides `CROSSCHECK_API_TOKEN` and `CROSSCHECK_READ_TOKEN`. `GET /api/whoami`
returns `actor`, `role` and `scopes` (a sorted list or `"all"`).
`run.created` records the label as `actor`;
direct runs use `CROSSCHECK_ACTOR` when set.

| Receipt verification API | Request and behavior |
| --- | --- |
| `POST /api/verify` | Send `{"receipt": ...}` or a nonempty `{"receipts": [...]}`. Readers and higher roles receive per-receipt checks and totals without a stored run or event log. |

## Persistence and backup

`POST /api/datasets` accepts CSV and Parquet (`.parquet` or `.pq`) together, one
file per table name. The warehouse stores validated tables as CSV in either case.

Everything that matters is in the SQLite file (`CROSSCHECK_DB`) plus uploaded datasets
under `CROSSCHECK_DATA_DIR/datasets`. Back up both:

```bash
sqlite3 crosscheck.db ".backup 'crosscheck-backup.db'"   # or stop the app and copy
tar czf datasets.tgz var/datasets
```

## Health, metrics and logs

- `GET /api/health` - liveness plus dataset hash and model mode.
- `GET /api/metrics` - Prometheus text (HTTP counters, run status, event counts).
- `GET /api/stats` - the same as JSON.
- Logs go to stdout (`docker logs -f <container>`); every response carries
  `X-Request-ID` and `Server-Timing` for correlation.

Suggested alerts: `crosscheck_runs_total{status="FAILED"}` increasing,
`crosscheck_runs_total{status="ESCALATED"}` increasing quickly, or mean latency from
`crosscheck_http_request_duration_ms_sum / crosscheck_http_requests_total` (the
middleware exports a cumulative sum and a count, not a histogram, so there is no p95).

## Exposing it safely

The demo defaults are open on purpose. Before putting it on the public internet:

1. Set `CROSSCHECK_TOKENS` or `CROSSCHECK_API_TOKEN` (then every `/api` route requires `Authorization: Bearer
   <token>`, except `/api/health`; the SSE stream also accepts `?token=` because
   EventSource cannot set headers).
2. Lower `CROSSCHECK_RATE_LIMIT` for your traffic.
3. Terminate TLS at a proxy (Caddy or nginx) and keep the app on a private network.
4. Restrict who can upload datasets - an uploaded dataset is executed as SQL (read-only,
   but still).

Example Caddyfile:

```
crosscheck.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

## Upgrades

The schema is created with `CREATE TABLE IF NOT EXISTS` at startup. For a version with
migrations, back up the database, pull, rebuild, and restart:

```bash
sqlite3 crosscheck.db ".backup 'pre-upgrade.db'"
git pull && docker compose up --build -d
```

## Troubleshooting

| Symptom | Check |
| --- | --- |
| 502 from the proxy | Is the container up? `docker compose ps`, then `curl localhost:8000/api/health` |
| `database is locked` | One process per database file; increase `busy_timeout` or stop the duplicate |
| Runs escalate immediately | Budgets: see the `budget.exhausted` event, or `CROSSCHECK_MAX_TOOL_CALLS` |
| Model fallback events | The endpoint or key is wrong; the run degrades on purpose (`model.fallback`) |
| Upload rejected | The 422 detail names the file, column and row |
