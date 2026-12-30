# Crosscheck

**The verification layer your analytics agent calls.**

A number is published only after a second agent re-derives it by a different method.
Every accepted answer ships with a receipt anyone can re-run, including any rejected
attempts. Ask your data a question from the console, CLI, API, Python SDK or
MCP; when two methods disagree, an adjudicator rules on rows before anything is published.

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-1E5B45.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-16570F.svg)](pyproject.toml)
[![Tests: 1,209](https://img.shields.io/badge/tests-1%2C209%20collected-1E5B45.svg)](#testing-and-quality)
[![Coverage: 93%](https://img.shields.io/badge/coverage-93%25-A67C2E.svg)](#testing-and-quality)
[![Protocol: v1](https://img.shields.io/badge/protocol-v1-A67C2E.svg)](docs/ARCHITECTURE.md)
[![CI](https://github.com/tejas0111/crosscheck/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/tejas0111/crosscheck/actions/workflows/ci.yml)

[![Crosscheck console: a live free-model run verified](docs/screenshots/console-live.png)](https://tejas0111.github.io/crosscheck/demo/)

**[Website & replay](https://tejas0111.github.io/crosscheck/)** ·
**[Documentation](https://tejas0111.github.io/crosscheck/guide/)** ·
**[Live console](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console)** (temporary demo instance; run Docker for durable use) ·
**[Receipt verifier](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify)** ·
**[Architecture](docs/ARCHITECTURE.md)** ·
**[Judge pack (2 min)](docs/JUDGE_PACK.md)** ·
**[Technical walkthrough (2:07)](https://tejas0111.github.io/crosscheck/assets/walkthrough.mp4)** ·
**[Demo film (80 s)](https://tejas0111.github.io/crosscheck/demo/)**

---

## See the correction in 30 seconds

**A live model's SQL dropped $19,201 from March enterprise revenue.** Its inner join
counted only orders with refunds, returning **$8,782.67**. Crosscheck independently
calculated **$27,983.67**. The adjudicator identified the faulty join, and the retry
used a `LEFT JOIN` to include orders without refunds. Both methods then agreed.

Open the [March report](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report) at **Rejected attempt**,
compare the SQL in the [event log](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/events.json), or
[replay both attempts](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_9be9faf8b3f3-p2) (26/26 portable checks).
This is part 3 of the recorded 2026 monthly trend. The child run `run_9be9faf8b3f3-p2`
is excluded from top-level counts. The Pages film shows a different run,
`run_31960e12fefa`, where revenue passed on attempt one without a dispute.

If the temporary host is down, use the [offline dispute](docs/SCENARIOS.md) after setup.

**Check the definition before using the number.** On the synthetic Q3 enterprise data,
`revenue:booked-all-statuses-v1` sums item quantity × unit price minus refunds across
all statuses: **$97,653.58**. Ask “What was net revenue in Q3 for completed enterprise
customers?” for **$89,558.33**. The $8,095.25 difference comes from three cancelled
and five refunded orders. Both methods share a definition and snapshot; neither can
decide which KPI finance intended or detect every missing row. These examples have
`same-snapshot` assurance, no independent ledger check.

Use an explicit status filter for built-in revenue. For custom metrics set
`CROSSCHECK_METRIC_CONTRACTS` to a [contract file](config/metrics.example.json);
set `CROSSCHECK_RECONCILIATION` to [snapshot-specific totals](config/reconciliation.example.json)
from an independent source to block publication on a mismatch. The example control is synthetic.

## Run it in 60 seconds

```bash
git clone https://github.com/tejas0111/crosscheck.git
cd crosscheck
docker compose up --build        # console at http://localhost:8000
```

Or from a Python environment:

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev,signing]"
CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json \
CROSSCHECK_RECONCILIATION=config/reconciliation.example.json \
  .venv/bin/crosscheck serve --port 8000
```

```bash
# verify the project's own guarantees (lint, types, tests, protocol run, oracle, MCP)
bash scripts/verify.sh
```

## How it works

Before either method runs, Crosscheck checks [known snapshot keys](docs/ARCHITECTURE.md#5-trust-boundaries-and-guardrails).
A duplicate refund ID or a child row pointing to a missing order stops publication
with counts and example IDs. These checks cannot detect every missing transaction.

1. **Propose.** The analyst writes one read-only SQL query, runs it in a sandbox, and
   claims the result. The SQL, rows and hash are stored as a content-addressed artifact.
   A stated number that does not match the artifact is corrected by the protocol.
2. **Challenge.** The verifier must use a *different* method — raw rows grouped per
   order in plain Python, no joins. A verifier that repeats the analyst's SQL method is
   rejected by the protocol.
3. **Verdict.** Agreement within one cent is `ACCEPTED`; otherwise `DISPUTED`.
4. **Adjudicate.** The adjudicator rules on the artifacts, names the culprit, and writes
   a targeted critique.
5. **Retry or escalate.** The analyst retries with the critique. When the budget is
   exhausted, the run ends `ESCALATED` and **publishes nothing**.
6. **Seal.** An accepted answer ships with a sealed receipt recording both methods,
   any rejected attempts and rulings. Hosted receipts are signed. Verification reruns
   the calculations against the pinned dataset snapshot.

The offline policy starts with a classic fan-out error on the seed warehouse:
joining refunds before aggregating duplicates item rows. The first query reports `$115,722.63`; the independent
row walk finds `$97,653.58`; the adjudicator points at the join; the retry lands on
`$97,653.58` and the independent method agrees.

| Question (Q3, enterprise) | First method | Independent | Failure mode caught |
| --- | ---: | ---: | --- |
| Net revenue | $115,722.63 | $97,653.58 | refund join inflated both sums |
| Order count | 150 | 55 | `COUNT(*)` counted joined rows |
| Average order value | $771.48 | $1,775.52 | inflated numerator over inflated denominator |
| Refund rate | 5.55% | 3.72% | inflated refunds and gross items before dividing |

A second pack covers subscription analytics (`data/demo-saas`): MRR is point-in-time
but the subscription table is append-only, so summing it counts each account per
historical row. The naive query returns `$78,219.77`; the latest-row-per-account
recompute returns `$44,004.82` for enterprise accounts.


## Judge Quickstart (5 minutes)

**Bundles contain raw data.** The ZIP includes the entire pinned snapshot, including
customer IDs in `orders.csv`, even for a filtered question. Share only with authorized
auditors, not publicly. For review without CSVs, send `GET /api/runs/{id}/receipt`
JSON after checking the question, SQL and results for sensitive details. A trusted
public key can authenticate a signed receipt; replay needs the matching data.

1. [Open the dispute](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report) or the [live console](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console).
2. **Verify both attempts locally.** From the checkout after the Python install above
   (Docker alone does not install the host CLI), download this synthetic bundle:

   ```bash
   curl -fsS -o bundle.zip "https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/bundle"
   unzip -q bundle.zip -d bundle
   .venv/bin/crosscheck verify bundle/receipt.json --dataset bundle/data
   ```

   Verification runs offline without a model key. Look for these lines among 26 passing checks:

   ```text
   [PASS] rejected[0].sql.value: expected 8,782.67, got 8,782.67
   [PASS] rejected[1].recompute.value: expected 27,983.67, got 27,983.67
   [PASS] accepted[0].sql.value: expected 27,983.67, got 27,983.67
   [PASS] rulings: 1 ruling(s) explain 2 rejected step(s)
   assurance: same-snapshot · external_truth: False · model_mode: online
   RECEIPT VERIFIED
   ```

3. **Tamper lab:** [Load that receipt](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_9be9faf8b3f3-p2). Leave **Re-seal after tampering** checked and click **Edit the answer (+$1)**.
   The checksum updates but `signature` and `answer` fail. See also the [API reference](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/docs).

**Walkthrough clarification (1:10–1:24).** Portable `verify` reruns rejected and
accepted calculations, checks ruling counts and nonempty critiques, and verifies the
hosted signature. It does not judge the reasoning or replay the event chain. The ZIP
contains an event digest, not the log. Add `--db path/to/run.db` with the original
run database to check the chain, event digest, stored receipt hash, model mode and
tolerance against the log.

## Features

- **Protocol, not prompt voting.** Typed state machine, artifact-grounded verdicts and
  adjudication, per-run budgets, targeted retries, and escalation with no publication.
- **Two real methods.** Read-only SQL sandbox + deterministic row-level recompute, with
  randomized challenge-copy checks that reject memorized constants and query branches.
- **Signed, re-runnable receipts.** Ed25519-signed (public key
  [`config/receipt-public-key.pem`](config/receipt-public-key.pem)); verification derives
  the algorithm from the trusted key, re-executes accepted and rejected steps, checks
  the question/metric/filter binding, and rejects edited or re-sealed receipts.
- **Self-contained verification bundles.** `GET /api/runs/{id}/bundle` (console
  **Download bundle**) returns a zip with `receipt.json`, the sealed CSV snapshot,
  `metric_contracts.json` for declared metrics, a print-friendly `report.html`,
  and the exact verify command. `crosscheck verify receipt.json --dataset data`
  needs no network, model or database. The same report is served at
  `GET /api/runs/{id}/report`, and the console **auto-verifies** a freshly issued
  receipt, showing every PASS/FAIL check and `RECEIPT VERIFIED` next to the answer.
- **Self-hosted API reference.** `GET /api/docs` renders the live OpenAPI schema from
  `/api/openapi.json` with local assets (strict-CSP safe, filterable by path/method).
- **Signed refusal records.** When a run refuses to publish (control-total mismatch,
  exhausted retries, no data), `GET /api/runs/{id}/refusal` returns a sealed,
  Ed25519-signed record of the question, dataset hash, reason, attempts and verdicts -
  never an answer. `crosscheck verify refusal.json` checks its seal, signature and
  optional event-chain binding, so a blocked number is auditable without being certified.
- **Tamper lab.** `/verify` lets you edit a real receipt, recompute its public checksum,
  and watch signature and re-execution checks fail.
- **Self-serve metrics and control totals.** Register JSON metric contracts and upload
  CSVs from the console or `POST /api/metrics/contracts`; bind slices to operator
  control totals via `POST /api/reconciliation/totals`. Accepted receipts seal the applied
  control total, so later edits affect new runs without rewriting old evidence.
- **Control-total veto.** Even when both methods agree, a mismatching operator-supplied
  ledger total blocks publication with no receipt.
- **Interfaces.** Web console, FastAPI + SSE, CLI, Python SDK, MCP server (`ask_data`,
  `verify_receipt`, `list_datasets`).
- **Data layer.** DuckDB by default; SQLite and PostgreSQL pushdown; CSV, Parquet,
  SQLite, DuckDB and directory datasets; per-dataset RBAC tokens.
- **Governance.** Optional bearer tokens, per-dataset scopes, read-only tokens, rate
  limiting, security headers, request IDs, Prometheus metrics, Docker Compose.

## Live model path

The agents can run on any OpenAI-compatible chat-completions endpoint
(`CROSSCHECK_MODEL_BASE_URL`, `CROSSCHECK_MODEL_API_KEY`, `CROSSCHECK_MODEL`). As of
2026-12-29, the evidence capture selected **44 model-backed receipts** (43 `online`, 1 labelled
`online-fallback`) using the free model `cheaperinference/beam-contributor` across four
datasets and built-in plus declared metrics. The protocol corrected each analyst
claim to its SQL artifact, four disagreements were adjudicated and resolved on retry
(those receipts re-execute the rejected step too), and **44/44 receipts re-verified
locally** from their downloaded bundles (`RECEIPT VERIFIED`, 17–25 checks at the time).
This measures replay, not request success: 21 are child runs and receiptless escalations
are excluded. The set
includes grouped counts, rankings, period/entity comparisons and a 12-month revenue
trend computed as 12 separately verified monthly receipts. The [historical JSON](docs/model-evidence.json)
includes those monthly receipts. The [December 30 coverage table](docs/MODEL_EVIDENCE.md)
counts 25 top-level runs, including receiptless escalations and excluding children
such as the March dispute.

**[Q3 average order value](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_f937de1c17e2/report) was an extraction error.**
The model's SQL returned revenue, order count and the correct AOV. Crosscheck initially
selected the revenue column, producing a **$97,653.58** AOV claim. Independent
verification caught the mismatch; a single-column retry verified **$1,775.52**.

The current verifier also checks `external_truth.consistent`. With default settings,
`run_31960e12fefa` passes 18/18 portable checks and `run_f937de1c17e2` passes 26/26.

If no endpoint is configured, the agents use a documented deterministic **offline
policy** (clearly labelled, never presented as a model). The model proposes plans and
SQL; schema checks, metric contracts, artifact binding and independent recomputation
decide what is published. Model failures fail closed by default
(`CROSSCHECK_MODEL_FALLBACK=none`); `policy` opts into a labelled `online-fallback`.
See [`docs/ONLINE_DEMO.md`](docs/ONLINE_DEMO.md) for recorded runs and configuration.

## CLI

```bash
crosscheck run "What was net revenue in Q3 for enterprise customers?"
crosscheck run "What was net revenue in Q3 for enterprise customers?" --json > receipt.json
crosscheck verify receipt.json --dataset data/demo
crosscheck verify-chain       # re-check every stored run's hash chain
crosscheck verify-all         # re-execute stored receipts against their snapshots
crosscheck report <run_id> --out report.html   # self-contained HTML audit report
python scripts/oracle_demo.py  # external-oracle path (fixture, clearly labelled)
crosscheck mcp                # MCP server over stdio
```

Supported built-ins: revenue, order count, average order value, refund rate, MRR. The
parser also handles grouped values (segment, region, status), rankings, period and
entity comparisons, and monthly series; questions outside the verifiable grammar are
refused with an explanation rather than answered as a different number.

Order status filters individual orders. Customer cohorts such as “customers who had
refunded orders” require a separate analysis and escalate without a receipt. Questions
use Unicode NFKC normalization and convert decimal digits to ASCII, so `Q3 ٢٠٢٥`,
`Q3 २०२५` and `Q3 ２０２５` all mean `Q3 2025`. For ISO dates, `from`,
`since` and `until` include the named day; `before` and `after` exclude it.

Use equality (`status = refunded`), not exclusions or inequalities. In the demo,
63 orders have that status but 103 have a refund row. **Orders with a refund**
requires an existence check and escalates without a receipt. Order dates refer to
creation, not refund events. For a single total, use one period or an ISO range
(`from 2026-04-01 until 2026-12-31`); quarter lists, `as of` and `to date` are
unsupported. Ask separately for a subset and the whole population. Subscription
revenue requires the SaaS pack; the orders pack cannot attribute it. The built-in
segment aliases include `mid‑market` and `small‑business`.

Ask for **net revenue** for the total or **average order value** for net revenue
divided by order count. “Average customer revenue” and “average net revenue”
escalate without a receipt; the built-in metrics do not compute customer averages.

For multiple metrics, put the shared scope after the list: “What was net revenue
and average order value for enterprise customers in Q3?” Ask separate questions
for different populations, order statuses or periods. If the planner detects mixed
or ambiguous scopes, it escalates before publishing any part or issuing a receipt.

## Metric contracts and custom schemas

Declare a metric pair in JSON (SQL template + independent row walk), either with
`CROSSCHECK_METRIC_CONTRACTS` or at runtime from the console/API. Contracts are validated
all-or-nothing, persisted, and reloaded by the API, CLI and MCP.

```json
{
  "metrics": [{
    "name": "open_tickets",
    "label": "Open tickets",
    "unit": "tickets",
    "requires": ["tickets"],
    "filter_table": "tickets",
    "first_pass_sql": "SELECT COUNT(*) AS value FROM tickets WHERE {filters}",
    "independent": {"table": "tickets", "op": "count"},
    "keywords": ["open tickets", "ticket count"],
    "statuses": ["open", "closed"]
  }]
}
```

Upload matching CSVs (or Parquet) as a named dataset; validation checks filter columns,
join columns, numeric fields and ISO dates, and rejects duplicate dataset names unless
`overwrite=true`. See [`docs/METRIC_CONTRACTS.md`](docs/METRIC_CONTRACTS.md) and
[`config/metrics.example.json`](config/metrics.example.json).

## Architecture

[Open the detailed system diagram (SVG)](web/assets/diagrams/system.svg) or
[trace a claim from question to receipt](docs/DIAGRAMS.md). The gallery also covers
workspace isolation, backend benchmarks and recorded online results.

```mermaid
flowchart LR
  UI[Web console] --> API[FastAPI + SSE]
  API --> ORCH[Orchestrator]
  ORCH --> PROTO[Protocol state machine]
  ORCH --> AGENTS[Planner / Analyst / Verifier / Adjudicator]
  AGENTS --> GW[Model gateway: OpenAI-compatible or offline policy]
  AGENTS --> TOOLS[Tool sandbox: read-only SQL + row recompute]
  PROTO --> EVENTS[(Hash-chained event log)]
  TOOLS --> ART[(Content-addressed artifacts)]
  EVENTS --> SSE[Event stream] --> UI
  ART --> RECEIPT[Signed receipt + snapshot]
```

- **State is the event log.** Every step is hash-chained; runs and receipts are
  projections that can be rebuilt.
- **Artifacts are authoritative.** A model's stated number is never trusted over the
  result its own tool produced.
- **Snapshots keep history verifiable.** A content-addressed CSV snapshot is saved at
  run start; receipts pinned to older data remain re-runnable when the warehouse changes.
- **Security boundaries.** Read-only SQL allowlist with row/time limits, validated agent
  output with one repair, per-run budgets and circuit breakers.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/adr/`](docs/adr).

## Configuration

Key environment variables (full list in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)):

| Variable | Purpose |
| --- | --- |
| `CROSSCHECK_DB` | SQLite database for runs, events, artifacts, receipts |
| `CROSSCHECK_WORKSPACE` | Namespaces SQLite and runtime state; empty preserves the original paths. CLI `--workspace`/`-w` overrides it |
| `CROSSCHECK_DATA_DIR` | Datasets, snapshots, DuckDB cache, persisted contracts/totals |
| `CROSSCHECK_DATASET` | Seed dataset directory (default `data/demo`) |
| `CROSSCHECK_MODEL_BASE_URL` / `_API_KEY` / `_MODEL` | OpenAI-compatible model endpoint |
| `CROSSCHECK_MODEL_FALLBACK` | `none` (fail closed) or `policy` (labelled fallback) |
| `CROSSCHECK_RECEIPT_KEY` | Private key used to sign receipts (or shared secret) |
| `CROSSCHECK_ABS_TOLERANCE` | Absolute numeric agreement floor (default `0.01`, one cent) |
| `CROSSCHECK_REL_TOLERANCE_BPS` | Relative numeric tolerance in basis points (`1 bp = 0.01%`; default `0`, disabled) |
| `CROSSCHECK_METRIC_CONTRACTS` | JSON metric-contract file |
| `CROSSCHECK_RECONCILIATION` | JSON operator control totals |
| `CROSSCHECK_ORACLE_DATASET` | Separately produced ledger/warehouse extract (CSV dir/file, SQLite, Parquet) used as an independent oracle |
| `CROSSCHECK_REQUIRE_ORACLE` | `1` = receipts must bind the independent oracle (`assurance: independent-source`) |
| `CROSSCHECK_API_TOKEN` / `CROSSCHECK_TOKENS` | Authentication and scoped roles |
| `CROSSCHECK_ALLOW_LOCAL_DATASETS=1` | Enable anonymous dataset/contract/total writes on a trusted local/demo instance |

Docker Compose stores all runtime state under the persistent `/data` volume. For a
managed container host, `crosscheck serve` listens on `$PORT` when set, `railway.json`
configures the Dockerfile with `/api/health`, and the Railway section in
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) covers the volume and variables.

### Tolerance policy

The default remains one cent absolute and no relative allowance, so existing receipts
and sample outputs behave exactly as before. Set both when larger or percentage-valued
metrics need relative slack:

```bash
export CROSSCHECK_ABS_TOLERANCE=0.01          # absolute floor
export CROSSCHECK_REL_TOLERANCE_BPS=5         # 5 bp = 0.05% relative tolerance
```

Two values agree when

```text
|a - b| <= max(CROSSCHECK_ABS_TOLERANCE,
              (CROSSCHECK_REL_TOLERANCE_BPS / 10000) * max(|a|, |b|)) + 1e-9
```

The two mechanisms are a floor, not additive: relative tolerance only helps large
numbers, while values near zero still have only the absolute tolerance. Negative
values use the same magnitude rule. The policy is applied consistently by the
protocol acceptance invariant, the verifier, adjudicator, SQL derivation probes,
reconciliation/oracle checks and receipt re-verification. New receipts seal it as
`tolerance: {abs_tolerance, rel_tolerance_bps}` (legacy receipts without the field use
the 0.01 absolute default), the run record/`run.created` event and `/api/health`
expose it.

Verification trust rules:

- **Legacy and default-policy receipts** (no `tolerance` field, or one sealing the
  default `0.01` absolute / `0` relative policy) are always verified under the default
  rule, even if the verifier's environment later sets a different tolerance. Changing
  `CROSSCHECK_ABS_TOLERANCE` / `CROSSCHECK_REL_TOLERANCE_BPS` never breaks verification
  of old or default receipts.
- **Custom-tolerance receipts** are verified under their sealed policy only when the
  verifier is independently trusted: CLI/API/MCP pass the configured environment policy
  and it must match the sealed policy; direct `verify_receipt` callers pass `tolerance=`
  explicitly, or the receipt is authenticated by a valid signature over the trusted
  key or by matching `run.created` event provenance. An unsigned, unprovenanced
  receipt cannot self-authorize a widened tolerance; verification fails closed under
  the strict default rule (`tolerance.policy`).
- Event-backed verification always emits `tolerance.provenance`: missing tolerance in
  `run.created` is accepted only for legacy default-policy receipts, non-object or
  invalid recorded tolerances fail, and a mismatch fails.
- Bundles encode custom tolerances with lossless float precision in their verify
  command, so the command reproduces the same policy exactly.

### Bring your own truth and issuer key

- **Operator control totals** (`CROSSCHECK_RECONCILIATION`, or **Set control total** in
  the console / `POST /api/reconciliation/totals`) are checked on every answered
  question; a mismatch blocks publication even when both methods agree.
- **Independent oracle dataset.** Point `CROSSCHECK_ORACLE_DATASET` at an extract produced
  outside Crosscheck (CSV directory/file, SQLite or Parquet with the same tables and
  columns), **or nominate an uploaded dataset at runtime** from the console's
  **Set oracle** control or `POST /api/oracle {"dataset": "<name>", "required": true}`
  (see `GET /api/oracle`, `DELETE /api/oracle`). Accepted receipts then seal `assurance: independent-source` and
  the oracle's `oracle_sha256`; verification re-derives the oracle value and reports
  `oracle.present` and `oracle.source-agrees`. Set `required` / 
  `CROSSCHECK_REQUIRE_ORACLE=1` to refuse any answer that is not bound to the oracle.
  Bundles for oracle-bound receipts include the oracle CSVs and the verify command sets
  `CROSSCHECK_ORACLE_DATASET=oracle`. `scripts/make_demo_oracle.py` builds only a plumbing
  fixture from the seed demo - it is not an external financial truth.
- **Own issuer key.** Set `CROSSCHECK_RECEIPT_KEY` to an Ed25519 private-key PEM on the
  server to sign receipts and refusal records with your issuer identity. Verifiers set
  `CROSSCHECK_RECEIPT_KEY` to the matching public-key PEM (or pass `key=` to
  `verify_receipt`); the algorithm is derived from the trusted key, never from the file.
  Other key types fall back to HMAC shared-secret mode. The bundled
  `config/receipt-public-key.pem` verifies the demo issuer's hosted receipts.

## Testing and quality

```bash
bash scripts/verify.sh            # ruff, mypy, pytest, protocol run, oracle fixture, MCP
python scripts/mutate.py --check  # validate mutation catalogue
python scripts/mutate.py --shard 0/10   # mutation testing (CI runs 10 shards)
```

- **1,209 tests** collected; 93% line coverage on the complete environment (PostgreSQL and
  signing extras installed; plain installs skip optional tests and report ~90%).
- CI runs lint, type checks, tests on Python 3.11 and 3.12, Docker build + smoke test,
  and 10 mutation shards that remove each promised rule and require the suite to fail.
- `docs/REPRODUCE.md` walks through reproducing the headline numbers; `docs/EVALUATION.md`
  documents the shadow-mode evaluation (400 plan-built runs, 0 accepted wrong answers)
  and its limits; `docs/DUCKDB.md`, `docs/SCALE.md` and `docs/LOADTEST.md` hold the
  measured 50,000-order backend comparison, scaling study and concurrent verification
  load test.

## Repository layout

```
src/crosscheck/     protocol, orchestrator, agents, tools, gateway, API, CLI, SDK, MCP
tests/              unit, integration and end-to-end tests
web/                console, landing page, static docs (no build step)
data/               seed datasets (demo warehouse, SaaS history, tickets)
config/             example metric contracts, reconciliation totals, receipt public key
scripts/            verification, mutation, benchmark, load-test, demo-video tooling
docs/               architecture, deployment, contracts, benchmarks, demo assets, ADRs
assets/video/       video source frames/audio used by the demo scripts
examples/           Python SDK and MCP examples
```

## Documentation

- [Judge pack](docs/JUDGE_PACK.md) · [FAQ](docs/FAQ.md) · [Event brief](docs/brief.md) · [Progress log](docs/PROGRESS.md) · [Architecture](docs/ARCHITECTURE.md) · [Deployment](docs/DEPLOYMENT.md) · [Security](SECURITY.md)
- [Metric contracts](docs/METRIC_CONTRACTS.md) · [Online model runs](docs/ONLINE_DEMO.md) · [Real-model evidence](docs/MODEL_EVIDENCE.md) · [Scenarios](docs/SCENARIOS.md)
- [Reproduce the results](docs/REPRODUCE.md) · [Benchmark](docs/BENCHMARK.md) · [Load test](docs/LOADTEST.md)
- [DuckDB](docs/DUCKDB.md) · [PostgreSQL](docs/POSTGRES.md) · [Scale](docs/SCALE.md) · [Evaluation](docs/EVALUATION.md)
- [Python SDK](docs/sdk.md) · [MCP server](docs/mcp.md) · [API reference](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/docs) (`/api/openapi.json`) · [Demo notes](docs/demo/NOTES.md) · [Demo script](docs/DEMO_SCRIPT.md)
- [Competitors](docs/COMPETITORS.md) · [Live state](docs/STATE.md)
- Rendered docs: [Guide](https://tejas0111.github.io/crosscheck/guide/) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Limitations

- **Same-author definitions.** The two methods are structurally independent (SQL engine
  vs row-level recompute) but authored by the same project; they can share a wrong
  business definition unless an operator supplies an oracle dataset or control total.
- **Declared contracts cover a bounded DSL.** Direct child joins, text/date filters,
  count/sum/avg and two-level ratio/difference compositions; deeper joins need a Python
  metric definition. Custom self-serve contracts are for engineers.
- **Model role is bounded.** The model proposes plans and SQL; deterministic protocol
  checks decide publication. Live-model latency and availability depend on the provider.
- **Default assurance is `same-snapshot`.** Without an independent oracle/control total
  configured, receipts prove internal consistency and re-execution, not external truth.
  New receipts seal `external_truth: true` only when they bind an independent oracle
  dataset/database (`oracle_sha256`) or an applied operator-supplied control total
  (`reconciliation_expected`); otherwise they seal `external_truth: false`. Verification
  rejects a receipt whose explicit `external_truth` disagrees with that sealed evidence
  (`external_truth.consistent`). Legacy receipts without the field derive the guarantee
  from their sealed oracle/control evidence. A control total is operator-supplied external
  truth, not an independent audit; the bundled demo control fixture is synthetic and
  labelled as such.
- **Unsigned local receipts.** Hosted receipts are Ed25519-signed; local offline-policy
  receipts are checksum-sealed and prove data/methods only unless verified with `--db`
  or a signing key.
- **Workspace namespacing, not enterprise RBAC.** `CROSSCHECK_WORKSPACE` (or
  `--workspace`) namespaces the SQLite file and runtime state directory per workspace,
  with optional token auth and dataset scopes inside the configured workspace. It is
  one configured workspace per API process, not per-token tenants or enterprise RBAC;
  seed datasets, env-configured contract/control-total files and the process-global
  custom metric registry are shared. The hosted
  demo instance is disposable and allows anonymous dataset/contract/control writes; run
  Docker with a token for any real deployment.

## License

Apache-2.0. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
