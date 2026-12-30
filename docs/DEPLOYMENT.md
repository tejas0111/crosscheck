# Deployment

Crosscheck is one stateless web process plus a SQLite file. There are no external
services, queues or model dependencies required: with no model gateway configured, the
deterministic offline policy runs everything, and the protocol checks are
provider-independent. Online model-backed agents are enabled by setting
`CROSSCHECK_MODEL_BASE_URL` to an OpenAI-compatible endpoint; the only required model
variable. `CROSSCHECK_MODEL` is optional (defaults to `gpt-4o-mini`), and
`CROSSCHECK_MODEL_API_KEY` is optional (if empty, no `Authorization` header is sent; most
hosted providers require one, keyless local endpoints can omit it). Free-tier quotas can
be exhausted (HTTP 429), and `CROSSCHECK_MODEL_FALLBACK=none` (default) fails closed
while `policy` opts into the labelled `online-fallback` mode.

For evaluation, the hosted review sandbox (if one is running) is temporary and may be
cold, slow, or unavailable; `docker compose up --build` locally provides the interactive
console and `/verify` lab, and the static GitHub Pages replay is a backend-free view of
the recorded live run/sample receipt only (it cannot run the API). Live-surface status is
tracked in [`docs/STATE.md`](STATE.md); no uptime is promised.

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

## Railway (managed container + persistent volume)

The same image runs unchanged on Railway. `crosscheck serve` listens on `$PORT` when
the platform sets one (falling back to 8000), and `railway.json` points Railway at the
Dockerfile with `/api/health` as the healthcheck.

1. Create a Railway project from this GitHub repository (or run `railway up` from a
   checkout). Railway builds the Dockerfile.
2. **Add a Volume mounted at `/data`.** The image already sets
   `CROSSCHECK_DATA_DIR=/data` and `CROSSCHECK_DB=/data/crosscheck.db`. Without the
   volume, runs, uploaded datasets and snapshots disappear on redeploy.
3. Set the service variables:

| Variable | Purpose |
| --- | --- |
| `CROSSCHECK_DATASET` | `/app/data/demo` (seed dataset; defaults to `/app/data/demo` when unset) |
| `CROSSCHECK_METRIC_CONTRACTS` | `config/metrics.example.json` to declare the ticket/support metrics |
| `CROSSCHECK_RECONCILIATION` | `config/reconciliation.example.json` for the labelled synthetic control-total demo |
| `CROSSCHECK_MODEL_BASE_URL`, `CROSSCHECK_MODEL_API_KEY`, `CROSSCHECK_MODEL` | any OpenAI-compatible endpoint and model (see `docs/ONLINE_DEMO.md`) |
| `CROSSCHECK_MODEL_FALLBACK` | `policy` on a public review demo (labelled `online-fallback`), `none` for fail-closed production |
| `CROSSCHECK_RECEIPT_KEY` | PEM private key for Ed25519 receipt signing. Use the issuer key whose public half is `config/receipt-public-key.pem` so hosted receipts verify against the bundled key; without it, receipts are checksum-sealed but unsigned (the verifier says so) |
| `CROSSCHECK_ALLOW_LOCAL_DATASETS` | `1` only for a public review demo: anonymous CSV uploads, metric contracts and control totals from the console (rate-limited; the console shows a disposable-sandbox banner) |
| `CROSSCHECK_API_TOKEN` / `CROSSCHECK_TOKENS` | Protected deployment: every `/api` route except `/api/health` requires a bearer token (CLI, SDK, MCP, curl; SSE accepts `?token=`). Do not combine with anonymous console writes |

4. Settings -> Networking -> Generate Domain. Verify `https://<domain>/api/health`
   reports `model`, `model_name` and `datasets`, then download a bundle from
   `https://<domain>/api/runs/<id>/bundle` and re-run `crosscheck verify` locally.

A public review deployment normally leaves `CROSSCHECK_API_TOKEN` unset and sets
`CROSSCHECK_ALLOW_LOCAL_DATASETS=1` so visitors can use the console and tamper lab.
That is a disposable demo posture - anyone with the URL can create runs, upload demo
datasets and add control totals. Back up `/data` (see "Persistence and backup") and
use token auth for anything real.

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
| `CROSSCHECK_WORKSPACE` | empty | Optional workspace name (`[A-Za-z0-9_-]{1,64}`). Namespaces the SQLite file as `<db_path>_<workspace>` and state under `<CROSSCHECK_DATA_DIR>/workspaces/<workspace>/`; CLI `--workspace`/`-w` overrides it per invocation. Empty keeps the historical flat paths |
| `CROSSCHECK_AUTO_DUCKDB` | `1` | Set to `0` to disable automatic DuckDB materialization |
| `CROSSCHECK_METRIC_CONTRACTS` | empty | JSON metric contracts to register (demo sets `config/metrics.example.json` for tickets-demo) |
| `CROSSCHECK_RECONCILIATION` | empty | JSON operator-supplied reconciliation/GL control totals; a mismatch vetoes publication, accepted receipts seal the applied `reconciliation_expected` total and verification re-checks it (the demo fixture in `config/reconciliation.example.json` is synthetic and labelled); runtime totals via `POST /api/reconciliation/totals` override per slice |
| `CROSSCHECK_ABS_TOLERANCE` | `0.01` | Absolute numeric agreement floor (one cent); must be non-negative and finite |
| `CROSSCHECK_REL_TOLERANCE_BPS` | `0` | Relative numeric tolerance in basis points (`1 bp = 0.01%`). Agreement uses `max(abs, rel_bps / 10000 * max(abs(a), abs(b))) + 1e-9`; values near zero get only the absolute floor. Sealed in new receipts and run config; legacy/default receipts keep verifying under the default rule, while custom-tolerance receipts require a matching configured policy in CLI/API/MCP. When no policy is supplied to `verify_receipt`, a valid signature or matching event provenance can authenticate the custom policy |
| `CROSSCHECK_DUCKDB` | empty | Existing DuckDB warehouse to open read-only |
| `CROSSCHECK_POSTGRES_DSN` | empty | Optional [PostgreSQL backend](POSTGRES.md) |
| `CROSSCHECK_WEB` | `web` | Static console/docs directory |
| `CROSSCHECK_MODEL_BASE_URL` | empty | Any OpenAI-compatible endpoint; the only variable needed to enable the online gateway; empty = offline policy |
| `CROSSCHECK_MODEL_API_KEY` | empty | Optional; never logged; if empty no `Authorization` header is sent (most hosted providers require a key; keyless local endpoints can omit it) |
| `CROSSCHECK_MODEL` | `gpt-4o-mini` | Optional model name for the endpoint |
| `CROSSCHECK_MODEL_FALLBACK` | `none` | `none` fails closed (aborts the run on model failure); `policy` explicitly opts into the labelled `online-fallback` mode |
| `CROSSCHECK_API_TOKEN` | empty | When set, every `/api` route requires `Authorization: Bearer <token>` (health stays public; SSE may use `?token=`) |
| `CROSSCHECK_RATE_LIMIT` | `120` | Mutations per client per minute |
| `CROSSCHECK_MAX_RETRIES` | `2` | Protocol retries before escalation |
| `CROSSCHECK_MAX_MODEL_CALLS` | `24` | Per run |
| `CROSSCHECK_MAX_TOOL_CALLS` | `24` | Per run |
| `CROSSCHECK_MAX_TOKENS` | `60000` | Per run |
| `CROSSCHECK_MAX_WALL_SECONDS` | `120` | Per run |

DuckDB is a core dependency. By default, the CLI and API materialize each dataset
under `duckdb/<dataset_sha256>.duckdb` in the workspace state directory and open the file
read-only to run SQL and randomized challenge copies. Use `--sqlite` on the CLI
or set `CROSSCHECK_AUTO_DUCKDB=0` to opt out. If DuckDB cannot be imported,
automatic execution falls back to SQLite transparently. For 50,000 orders,
[`docs/DUCKDB.md`](DUCKDB.md) measured **3,128 ms / 338 MB peak RSS** with DuckDB vs
**31,131 ms / 457 MB** with in-memory SQLite on one disputed run (run time varies with
machine load). The production/warehouse PostgreSQL path requires the `postgres` extra
(the Docker image includes it) and `CROSSCHECK_POSTGRES_DSN`; it takes precedence over
automatic DuckDB and does not replace the SQLite event store. See
[`docs/POSTGRES.md`](POSTGRES.md) for its separate measurements (SQLite 18,400 ms,
PostgreSQL 17,467 ms, DuckDB 2,175 ms).

## Team access

Set `CROSSCHECK_TOKENS` to comma- or semicolon-separated `label:role:token` or
`label:role:token@dataset1|dataset2` entries. Send only the token in the bearer header.

```sh
export CROSSCHECK_TOKENS="alice:admin:${ADMIN_TOKEN},bob:analyst:${ANALYST_TOKEN}@demo,carol:reader:${READER_TOKEN}@demo|demo-saas"
```

| Role | Permissions in the configured workspace |
| --- | --- |
| `reader` | Read all runs and datasets, verify receipts |
| `analyst` | Reader permissions plus start and resume runs |
| `admin` | All operations, including dataset uploads and deletions |

Omit the suffix or use `@*` for all datasets. Otherwise, list distinct dataset names
matching `[a-z0-9][a-z0-9_-]{1,40}`. The scope narrows the role: lists show only
allowed datasets and runs, and direct access to other datasets or runs returns 403.
Only unrestricted admins can create or delete datasets. `POST /api/verify` reports
a failed `dataset.scope` check for each out-of-scope receipt and continues the batch.

This is optional API access control (token roles plus dataset scopes) inside one
configured workspace, not enterprise multi-tenant RBAC. Tokens are not workspace
credentials. Health, stats and metrics report only the configured workspace.

Use labels matching `[A-Za-z0-9_.-]{1,40}` and unique, nonempty bearer tokens
without whitespace or any of `:`, `@`, `|`, `,`, `;`. A nonempty list
overrides `CROSSCHECK_API_TOKEN` and `CROSSCHECK_READ_TOKEN`. `GET /api/whoami`
returns `actor`, `role` and `scopes` (a sorted list or `"all"`).
`run.created` records the label as `actor`;
direct runs use `CROSSCHECK_ACTOR` when set.

| Receipt verification API | Request and behavior |
| --- | --- |
| `POST /api/verify` | Send `{"receipt": ...}` or a nonempty `{"receipts": [...]}`. Readers and higher roles receive per-receipt checks and totals without a stored run or event log. |

## Workspace namespacing

Set `CROSSCHECK_WORKSPACE` (or pass `--workspace`/`-w` to CLI commands) to separate
state by project or team:

- SQLite database: `<CROSSCHECK_DB>_<workspace>` (for example `crosscheck.db_team`).
- State directory: `<CROSSCHECK_DATA_DIR>/workspaces/<workspace>/` containing uploaded
  datasets, snapshots, DuckDB cache, `metric_contracts.json`, `reconciliation.json` and
  `oracle.json`.
- Allowed names match `[A-Za-z0-9_-]{1,64}`; empty is the default and keeps the
  historical flat paths exactly. A CLI `--workspace`/`-w` flag overrides
  `CROSSCHECK_WORKSPACE` for that invocation (including `-w ""` to reset, and a valid
  flag bypasses an invalid env value).
- One API server process serves one configured workspace. Seed datasets
  (`CROSSCHECK_DATASET`), env-configured contract/control-total files and the
  in-process custom metric registry are shared by that process. Runtime uploaded
  datasets, snapshots, control totals, oracle selection, saved contracts, runs, events
  and receipts are isolated per workspace on disk.

## Independent oracle and issuer key

An operator can raise a receipt above `same-snapshot` assurance without code changes:

```bash
# A separately produced extract with the same table/column names (CSV dir/file, SQLite, Parquet)
export CROSSCHECK_ORACLE_DATASET=/srv/ledger-extract
export CROSSCHECK_REQUIRE_ORACLE=1   # optional: refuse any answer not bound to the oracle
```

Accepted receipts then seal `assurance: independent-source`, `external_truth: true`
and `oracle_sha256`; when verifying, give the same extract
(`CROSSCHECK_ORACLE_DATASET=... crosscheck verify ...` or
`verify_receipt(..., oracle=ledger_dataset)`) so `oracle.present` and
`oracle.source-agrees` are reported. Control totals supplied via
`CROSSCHECK_RECONCILIATION` or `POST /api/reconciliation/totals` also produce
`external_truth: true` when applied; they are operator-supplied external truth, not an
independent audit, and the bundled demo fixture is synthetic and labelled.

On a running service you can nominate an uploaded dataset as the oracle without a
restart:

```bash
# upload the separately produced extract as a dataset (console or POST /api/datasets)
curl -s -X POST "$URL/api/oracle" -H 'Content-Type: application/json' \
  -d '{"dataset": "ledger", "required": true}'
curl -s "$URL/api/oracle"          # {"source": "runtime", "dataset": "ledger", "required": true, ...}
curl -s "$URL/api/health"          # oracle_configured true, assurance_policy "required"
curl -s -X DELETE "$URL/api/oracle"  # clear it for the next runs
```

The selection persists in `oracle.json` in the workspace state directory; the orchestrator reloads
it before every run, `/api/runs/{id}/verify` checks against the same dataset, and
bundles for oracle-bound receipts include `oracle/*.csv` with the matching
`CROSSCHECK_ORACLE_DATASET=oracle` verify command. If the nominated dataset is removed,
runs fail closed (escalate) while the requirement is on. A scoped token cannot change the
workspace oracle.

To sign receipts and refusal records with an operator identity, generate an Ed25519 key
pair and set the private PEM as `CROSSCHECK_RECEIPT_KEY` on the service; verifiers set
`CROSSCHECK_RECEIPT_KEY` to the public PEM (or pass `key=` to `verify_receipt`). The
verification algorithm is derived from the trusted key, never from the file.

## Persistence and backup

`POST /api/datasets` accepts CSV and Parquet (`.parquet` or `.pq`) together, one
file per table name. The warehouse stores validated tables as CSV in either case.

Everything that matters is in the SQLite file (`CROSSCHECK_DB`, or
`<db>_<workspace>` when `CROSSCHECK_WORKSPACE` is set) plus uploaded datasets
under `CROSSCHECK_DATA_DIR/datasets` (or
`CROSSCHECK_DATA_DIR/workspaces/<workspace>/datasets` for a workspace). Back up both:

```bash
sqlite3 crosscheck.db ".backup 'crosscheck-backup.db'"   # or stop the app and copy
tar czf datasets.tgz var/datasets
# workspace example:
sqlite3 crosscheck.db_team ".backup 'crosscheck-team-backup.db'"
tar czf team-state.tgz var/workspaces/team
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
| Online model returns HTTP 429 | Free-tier quota exhausted or rate-limited; use your own key/model or leave the gateway unset for the zero-key offline policy |
| Hosted review sandbox cold or unreachable | Temporary sandbox, not uptime-backed; run `docker compose up --build` locally for the interactive console/`/verify` lab, or use the static Pages replay for the recorded live run/sample receipt (see [`docs/STATE.md`](STATE.md)) |
| Upload rejected | The 422 detail names the file, column and row |
