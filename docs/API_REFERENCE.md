# API Reference

Crosscheck HTTP API reference. Rendered locally from `/api/openapi.json`; the same JSON
powers the Python SDK, the MCP server, and the self-hosted docs at `/api/docs`.

All paths are relative to the API base (`/api/` unless otherwise noted). Responses are JSON
unless otherwise noted. Most mutation endpoints require a bearer token; sandbox/demo mode
allows anonymous writes for evaluation purposes.

## Base URL

```
http://localhost:8000
```

## Authentication

| Scheme | Description |
|---|---|
| **Bearer token** (`CROSSCHECK_API_TOKEN`) | Protects all mutation endpoints and scoped dataset access. Tokens are parsed into `scopes` (dataset names) and an `actor`. |
| **No token** (demo/sandbox) | `CROSSCHECK_API_TOKEN` unset and no tokens configured → anonymous mode. Mutation endpoints that touch datasets check `allow_local_datasets`; only "demo" dataset is writable without a token. |
| **Read token** (`CROSSCHECK_READ_TOKEN`) | Grants read access without write scopes; appears as `scopes: null` (all datasets visible) in `/api/whoami`. |

> **Token auth protected deployment** — set `CROSSCHECK_API_TOKEN` for production use.
> **Demo anonymous writes** — no token needed for the `demo` dataset in sandbox mode.

---

## Health

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/health` | Service health: dataset hash, model mode, oracle status, warehouse backend, tolerance policy. | None |
| `GET` | `/health` | Liveness probe alias for `/api/health`. | None |

**Response (`HealthOut`):**

```json
{
  "ok": true,
  "dataset": "demo",
  "dataset_sha256": "abc123...",
  "datasets": 1,
  "model": "online" | "offline-policy",
  "model_name": "gpt-4o-mini",
  "warehouse_backend": "sqlite" | "duckdb" | "postgres",
  "oracle_configured": true | false,
  "assurance_policy": "required" | "optional",
  "declared_metrics": 0,
  "tolerance": {}
}
```

---

## Runs

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `POST` | `/api/runs` | Create a new run with a question. Body: `{question, dataset?, pace_ms?}`. | Required (scoped to dataset) |
| `GET` | `/api/runs` | List runs with pagination. Query: `limit` (1–200), `offset`. | Scoped: only visible runs; unbounded token returns total count in `X-Total-Count`. |
| `GET` | `/api/runs/{run_id}` | Get run detail + receipt + event summaries. | Required (scoped to run's dataset) |

**`GET /api/runs/{run_id}` response (`RunDetailOut`):**

```json
{
  "run": { "id": "run_abc123", "question": "...", "dataset": "demo", "status": "COMPLETED" | "ESCALATED" | "FAILED", ... },
  "answer": {...} | null,
  "receipt_hash": "sha256...",
  "assurance": "signed" | "",
  "model_mode": "online" | "offline-policy",
  "external_truth": true | false,
  "claims": [...],
  "chain_valid": true,
  "parts": [...],
  "ranking": {...} | null,
  "comparison": {...} | null,
  "series": {...} | null,
  "escalation": {...} | null,
  "failure": {...} | null
}
```

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `POST` | `/api/runs/{run_id}/resume` | Resume a non-terminal run. | Required |
| `GET` | `/api/runs/{run_id}/events` | SSE stream of events for a run. Headers: `Last-Event-ID`. Rate-limited to 1 concurrent stream per client. | Required |
| `GET` | `/api/runs/{run_id}/events.json` | Return all events for a run as JSON array. | Required |
| `GET` | `/api/runs/{run_id}/receipt` | Return the sealed receipt JSON. | Required |
| `GET` | `/api/runs/{run_id}/bundle` | Download a self-contained zip: receipt, dataset CSVs, contract, README. | Required |
| `GET` | `/api/runs/{run_id}/report` | Human-readable HTML audit report. | Required |
| `POST` | `/api/runs/{run_id}/verify` | Re-verify a stored receipt against its run's data and event log. | Required |
| `GET` | `/api/runs/{run_id}/refusal` | Signed refusal record if the run was escalated/refused. Returns 409 if not refused. | Required |

---

## Events

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/runs/{run_id}/events` | SSE stream (see Runs above). | Required |
| `GET` | `/api/runs/{run_id}/events.json` | Full event log as JSON. | Required |

**Event types include:** `model.called`, `model.response`, `model.token_usage`, `claim.proposed`, `challenge.issued`, `verdict.rendered`, `run.escalated`, `run.failed`, `verification.started`, `verification.completed`, `oracle.answered`, `control_total.matched`, `refusal.requested`, etc.

---

## Verification (Portable)

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `POST` | `/api/verify` | Replay submitted receipts without a stored run or event log. Body: `VerifyReceiptIn` (single) or `VerifyBatchIn` (list). | Required (scoped to receipt datasets) |
| `POST` | `/api/receipts/seal` | Recompute a receipt's public checksum (for tamper demos). Body: `VerifyReceiptIn`. | Required |

**`POST /api/verify` request:**

```json
{
  "receipt": { ... }
}
```

or for batch:

```json
{
  "receipts": [{ ... }, { ... }]
}
```

**Response (`VerifyBatchOut`):**

```json
{
  "ok": true,
  "count": 2,
  "verified": 2,
  "receipts": [
    {
      "receipt_hash": "sha256...",
      "run_id": "run_abc123",
      "assurance": "signed",
      "model_mode": "online",
      "ok": true,
      "checks": [
        { "name": "dataset.scope", "ok": true, "detail": "" },
        { "name": "events_hash", "ok": true, "detail": "" },
        ...
      ],
      "provenance_checked": true,
      "external_truth": false
    }
  ]
}
```

---

## Datasets

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/datasets` | List all registered datasets (name, sha256, tables, metrics). Scoped to token's datasets. | Token scoped or all (no token) |
| `GET` | `/api/datasets/{name}` | Get dataset info by name: tables, row counts, source, metrics. | Required (scoped) |
| `POST` | `/api/datasets` | Upload a new dataset. Multipart: `name`, `files` (CSV/Parquet), `overwrite`. | **Demo only** — no token needed for `demo`; other names need a token or `overwrite=true`. |
| `DELETE` | `/api/datasets/{name}` | Delete a dataset. | Required (scoped) |

**Upload multipart form fields:**

- `name` (required): dataset name, 2–41 chars
- `files`: one or more `UploadFile` — CSV or Parquet table files
- `overwrite`: `true` to replace an existing dataset (only for non-demo names)

---

## Oracle

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/oracle` | Get oracle configuration: runtime config, dataset SHA, availability, required flag. | None |
| `POST` | `/api/oracle` | Nominate an uploaded dataset as the workspace oracle. Body: `{dataset, required?}`. | **Anon only** — scoped tokens rejected |
| `DELETE` | `/api/oracle` | Clear the workspace oracle config. | **Anon only** — scoped tokens rejected |

---

## Reconciliation Control Totals

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/reconciliation/totals` | List all control total bindings as `{dataset_sha256, metric, filters, expected, label}`. Scoped to token's datasets. | Token scoped |
| `POST` | `/api/reconciliation/totals` | Bind a dataset/metric/filter slice to an operator-supplied control total. Body: `ControlTotalIn`. | Required (scoped) |

**`ControlTotalIn` fields:**

| Field | Type | Notes |
|---|---|---|
| `dataset_sha256` | `str` (64 chars) | SHA-256 of the dataset |
| `metric` | `str` (1–80 chars) | Metric name |
| `filters` | `dict[str, str]` | Allowed keys: `segment`, `start`, `end`, `status`, `region` |
| `expected` | `float` | The expected control total value |
| `label` | `str` (0–200 chars) | Optional label/note |

**`ControlTotalOut` + `ControlTotalListOut`** wrap the same fields.

---

## Metric Contracts

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/metrics/contracts` | List all declared metric contracts: name, label, unit, required tables, keywords. | None |
| `POST` | `/api/metrics/contracts` | Register a new metric contract at runtime. Body: arbitrary dict of metric definitions. | **No scoped tokens** — raises 403 if token has scopes |

**Response (`MetricContractRegisteredOut`):**

```json
{
  "registered": ["metric_name_1", "metric_name_2"],
  "metrics": [...]
}
```

---

## Metrics (Prometheus)

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/metrics` | Prometheus metrics exposition: process stats, run summary, event counts by type, receipt total. | None |

```text
# HELP crosscheck_runs_total Runs by status
# TYPE crosscheck_runs_total gauge
crosscheck_runs_total{status="COMPLETED"} 3
# HELP crosscheck_receipts_total Sealed receipts
crosscheck_receipts_total 1
# HELP crosscheck_events_total Events by type
crosscheck_events_total{type="model.called"} 12
```

## Stats

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/stats` | Process metrics, run summary, event counts, dataset count. | None |

```json
{
  "process": {...},
  "runs": {"total": 5, "by_status": {"COMPLETED": 3, ...}},
  "events": {"model.called": 12, ...},
  "datasets": 1
}
```

---

## Who Am I

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/whoami` | Resolve the current token's actor, role, and dataset scopes. | None |

```json
{
  "scopes": ["demo"] | "all",
  "actor": "user@example.com",
  "role": "admin" | "user" | ""
}
```

---

## Demo Dataset Info

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/demo/dataset` | Info for the built-in `demo` dataset (tables, row counts, sample question). | Required (any token, or demo sandbox) |

```json
{
  "name": "demo",
  "sha256": "...",
  "tables": {"events": 200, "responses": 1},
  "sample_question": "What was net revenue in Q3 for enterprise customers?"
}
```

---

## Cross-links to existing docs

- [`JUDGE_PACK.md`](JUDGE_PACK.md) — oracle and refusal logic
- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Docker/Railway setup, env vars
- [`REPRODUCE.md`](REPRODUCE.md) — reproducibility, snapshots, WAL
- [`sdk.md`](sdk.md) — Python client usage
- [`mcp.md`](mcp.md) — MCP server protocol
- [`FAQ.md`](FAQ.md) — common questions

---

## OpenAPI Schema

The full machine-readable schema is available at `/api/openapi.json`. The self-hosted
HTML UI is at `/api/docs` (CSP-safe, no external CDN dependencies).
