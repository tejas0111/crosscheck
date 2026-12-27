# Crosscheck

**The verification layer your analytics agent calls.**

A number is published only after a second agent re-derives it by a different method -
and every answer ships with a receipt anyone can re-run, including the wrong attempt it
caught. Ask your data a question, or let another agent ask it; if the methods disagree,
the adjudicator rules on rows before anything is published.

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-1E5B45.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-16570F.svg)](pyproject.toml)
[![Tests: 953](https://img.shields.io/badge/tests-953%20passing-1E5B45.svg)](#engineering-quality)
[![Coverage: 93%](https://img.shields.io/badge/coverage-93%25-A67C2E.svg)](#engineering-quality)
[![Protocol: v1](https://img.shields.io/badge/protocol-v1-A67C2E.svg)](docs/ARCHITECTURE.md)
[![CI](https://github.com/tejas0111/crosscheck/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/tejas0111/crosscheck/actions/workflows/ci.yml)

[![Watch the demo](docs/screenshots/console-live.png)](https://tejas0111.github.io/crosscheck/demo/)

**[Website & replay](https://tejas0111.github.io/crosscheck/)** ·
**[GitHub](https://github.com/tejas0111/crosscheck)** ·
**[Live review console](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console)** (temporary sandbox; `docker compose up --build` is the durable path) ·
**[Try to forge a receipt](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify)** ·
**[Docs](https://tejas0111.github.io/crosscheck/guide/)** ·
**[Replay & film](https://tejas0111.github.io/crosscheck/demo/)** ·
**[Architecture](docs/ARCHITECTURE.md)** · **[Technical walkthrough (2:07)](https://tejas0111.github.io/crosscheck/assets/walkthrough.mp4)** ([captions](docs/demo/crosscheck-walkthrough.srt)) · **[Judge pack](docs/JUDGE_PACK.md)**

## Run it in 60 seconds

```bash
docker compose up --build        # console at http://localhost:8000
# or, in a Python environment with `uv pip install -e ".[dev,signing]"`:
bash scripts/verify.sh           # lint, types, 953 tests, a protocol run, oracle, MCP
```

## How this differs from adjacent tools

| Adjacent tool | What it establishes | What Crosscheck adds |
| --- | --- | --- |
| [veriSQL](https://github.com/Sneha21032004/veriSQL) | Pre-execution SQL/AST checks and an audit log | Re-derives the **number** by a second method; checks happen before *and* after execution |
| [DataCharter](https://datacharter.dev/provenance.html) receipts | What the agent read/was returned (signed provenance) | Re-executes the derivation and makes the answer fail if the data changed; provenance alone does not prove the number |
| [AuditWeave](https://arxiv.org/html/2607.09682) | Tamper-evident evidence trail (explicitly not correctness) | The missing correctness gate: publication requires a second, different derivation |
| [Datafold Data Diff](https://www.datafold.com/data-diff) | Table-to-table value reconciliation across databases | Reconciles two derivations of one answer, with a retry ruling and receipt |
| [Nominal](https://nominal.so/agents/bank-reconciliation-agents) | Agentic accounting reconciliation in closed ERP/bank workflows | A callable verification layer for analytics agents with a re-runnable answer receipt (control totals included) |

See [round-128 research](docs/research/round128-rules-competitors.md) for sources and limits.

---

## The problem

AI assistants are fluent and unauditable. Ask for a number and you get total confidence
with no evidence. Multi-agent systems make it worse: more agents produce more confident
wrong answers, and "the agents agreed" means nothing when they share the same blind spot.

This is not a niche worry. In Devpost's 2026 developer data, the top blockers for teams
building with AI are API cost (43%), **reasoning errors (40%)** and **unpredictable
outputs (32%)** - two of the top three are trust in what the model produced. A number you
cannot defend is a liability, not a deliverable.

## A real live-model run (recorded 26 Dec 2026)

![Live console run of a free model, verified](docs/screenshots/console-live.png)

The running service produced `run_31960e12fefa` with a **free online model**
(`cheaperinference/beam-contributor` through an OpenAI-compatible gateway,
`model_mode: online`). It asked for Q3 enterprise net revenue; the planner and analyst
made four live model calls, the protocol corrected the stated claim to the SQL artifact
**$97,653.58**, the verifier re-derived the same figure from 131 item rows / 20 refunds,
and the run was `ACCEPTED` on attempt 1 with **delta $0.00** and a verified receipt
(`POST /api/runs/run_31960e12fefa/verify` → `ok: true`). Loading that receipt in the
tamper lab and adding `$1` (re-sealed) is rejected: 2 of 17 checks fail (`signature` and `answer`).

- **Committed evidence:** [`web/assets/demo-run.json`](web/assets/demo-run.json) (full
  exported run, events and receipt) · [`docs/demo/NOTES.md`](docs/demo/NOTES.md) ·
  [`docs/screenshots/console-live.png`](docs/screenshots/console-live.png)
- **Pages replay:** [tejas0111.github.io/crosscheck](https://tejas0111.github.io/crosscheck/demo/)
  replays this run statically. The temporary live console sits at
  [`/console`](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console).
- **In the film:** the 80.0-second hero cut (`docs/demo/crosscheck-demo.mp4`) opens on
  this live run and carries the badge `LIVE FREE MODEL - BEAM-CONTRIBUTOR - MODEL_MODE ONLINE`.
  The 2:07 technical walkthrough was recorded earlier under the offline policy and
  keeps its `OFFLINE POLICY - NO MODEL KEY` badge.

## Try to forge a receipt (20 seconds)

![Tamper lab](docs/screenshots/verifier-verified.png)

Open [`/verify`](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify) on the
running service (or read the [Pages verifier notes](https://tejas0111.github.io/crosscheck/verify/)).
By default it loads the sample offline-policy receipt and verifies it statelessly
(**25/25 checks passed**, signature included); [`/verify?run=run_31960e12fefa`](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_31960e12fefa)
loads the live free-model receipt (**17/17**, Ed25519-signed). Press **Edit
the answer (+$1)**: the page recomputes the seal (a checksum everyone can compute), then
re-executes the SQL and the independent recompute against the dataset hash. The seal
passes and **two checks fail**: `signature` (the body changed after issuance) and
`answer` (`97,654.58 vs evidence 97,653.58`) - 23/25 on the sample and 15/17 on the
live receipt. **Restore the real receipt** returns to verified.

## Who pays

An analytics or finance team preparing a board-level or audited report that must defend a
number. The user is the analyst on the hook for the number; the buyer is the data or
analytics lead. Crosscheck is sold as a per-verified-answer verification layer behind the
analytics agent they already use (API, SDK, MCP), not as a replacement BI suite - see
[`submission/BUSINESS_CASE.md`](submission/BUSINESS_CASE.md).

## What Crosscheck does

Crosscheck is a multi-agent runtime in which **a number is only shown after a second agent
re-derives it by a different method** - and when the two disagree, a third agent adjudicates
before anything reaches the user.

1. **Propose.** The analyst writes one read-only SQL query, runs it, and claims the result.
   The SQL, rows and hash are stored as an artifact. A stated number that does not match the
   artifact is corrected by the protocol, not trusted from the text.
2. **Challenge.** The verifier must use a *different* method - raw rows grouped per order in
   plain Python, no joins. The protocol rejects a verifier that repeats the analyst's method.
3. **Verdict.** Agreement (within one cent) is `ACCEPTED`; otherwise `DISPUTED`.
4. **Adjudicate.** The adjudicator rules on the artifacts, names the culprit, and writes a
   targeted critique. It may decline to be actionable.
5. **Retry or escalate.** The analyst retries with the critique. When the budget is gone, the
   run ends `ESCALATED` and **publishes nothing**.
6. **Refuse what it cannot check.** A question that names no verifiable metric - or asks for
   an analysis the protocol does not do (a forecast, an arbitrary rate, an unsupported
   grouping, a union with "or", more than one value per dimension, or a mixed/ambiguous
   period such as a month plus a quarter) - is refused with an explanation instead of being
   answered as some other number. Supported decompositions: by segment, region or status; by month or monthly
   trend in a named year; highest/lowest segment/region rankings; quarter-over-quarter and
   entity comparisons.
   Relative periods
   (`last quarter`, `this month`, `last year`) resolve from the **dataset's latest date**,
   never wall-clock time, and the receipt seals the exact ISO period.
7. **One claim per run.** A multi-part plan
   runs each part as its own verified run, in order (`start_all`, used by the CLI and the API;
   part runs are `{run_id}-p1`, `-p2` ...) - never a silent truncation to the first part.
   A question grouped **by segment, region or status** expands into one part per value.
   Additive metrics such as revenue sum across groups; averages and rates do not.
   A ranking question (`"Which segment/region had the highest or lowest net revenue in Q3?"`)
   uses the same decomposition, then emits a hash-chained `ranking.computed` event sealing each
   part's value and receipt hash; `/api/runs/{id}` exposes it as `ranking`.
   A period comparison (`"How much did net revenue change from Q2 to Q3 for enterprise
   customers?"` or `"Compare net revenue in Q2 and Q3 for enterprise customers"`) runs both
   periods as separately verified receipts and emits `comparison.computed` with both values,
   the delta and percent change - only when every part is accepted (no partial comparison).
   Entity comparisons (`"Compare net revenue for enterprise and smb in Q3"`, `between`, `vs`)
   work the same way. A monthly trend (`"What was the monthly trend of net revenue in 2026
   for enterprise customers?"`, `"by month"`) runs 12 verified monthly receipts and, only
   when all are accepted, emits a sealed `series.computed` with points, first/last, change
   and direction; the CLI prints a `series:` summary, `/api/runs/{id}` exposes
   `series`, and the console renders the 12 monthly points with their receipts. API
   run detail exposes `escalation.reason` and the console shows it, so a refusal reads
   as "I can't verify that" rather than a silent failure. `POST /api/datasets` accepts Parquet tables or a
   mixed CSV/Parquet upload; the uploaded demo Parquet export
   keeps the exact canonical dataset SHA-256.

The full state machine, invariants and data model are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## 60-second quick start

**Operate it:** `docker compose up --build` for a durable local deployment;
`docs/DEPLOYMENT.md` lists every environment variable and the `admin` / `analyst` /
`reader` token model (`CROSSCHECK_TOKENS`, optional per-dataset scopes);
`crosscheck benchmark --orders N` measures SQLite vs DuckDB; [`SECURITY.md`](SECURITY.md) is
the threat model; `docs/SCALE.md`, `docs/DUCKDB.md` and `docs/POSTGRES.md` cover
scaling; `docs/REPRODUCE.md` reproduces every number in this repository.

```bash
docker compose up --build     # then open http://localhost:8000
```

Or without Docker:

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json \
CROSSCHECK_RECONCILIATION=config/reconciliation.example.json \
  .venv/bin/crosscheck serve --port 8000
```

The two demo configs turn on the custom `tickets-demo` metrics and the synthetic ledger
control total used by scene two; without them the API still serves the base packs. See
[`docs/SCENARIOS.md`](docs/SCENARIOS.md) for the commands and expected outputs of all
three scenes.

Try it from the terminal too:

```bash
source .venv/bin/activate
crosscheck run "What was net revenue in Q3 for enterprise customers?"
crosscheck run "What was net revenue in Q3 for enterprise customers?" --json > receipt.json
crosscheck verify receipt.json --dataset data/demo
crosscheck run "Compare net revenue for enterprise and smb in Q3" --json > multi-receipts.json
crosscheck verify multi-receipts.json --json   # scriptable result for a receipt or an array
# multi-part run --json keeps the receipts array and attaches sealed summaries as
# each receipt's "derived" (ranking / comparison / series), outside the receipt hash
crosscheck verify-chain            # re-check every stored run's event hash chain
crosscheck verify-all              # re-execute every stored receipt against its snapshot
crosscheck benchmark --orders 5000 # measured SQLite vs DuckDB (add --postgres-dsn to include live Postgres)
```

To see the independent-source assurance path (an acceptance-gating second dataset
extract, sealed as `oracle_sha256`), generate the plumbing fixture and require it:

```bash
python scripts/make_demo_oracle.py /tmp/demo-oracle   # reformatted demo extract, not a certified ledger
CROSSCHECK_ORACLE_DATASET=/tmp/demo-oracle CROSSCHECK_REQUIRE_ORACLE=1 \
  crosscheck run "What was net revenue in Q3 for enterprise customers?"
```

**DuckDB is a core dependency** included in `pip install .`. By default, the CLI
and API materialize the dataset into a hash-keyed DuckDB file and open it read-only
to run SQL, table-read checks and randomized challenge copies. Opt out with
`crosscheck run --sqlite` or `CROSSCHECK_AUTO_DUCKDB=0`. If DuckDB cannot be
imported, automatic execution falls back to in-memory SQLite transparently.

Every run also writes an immutable content-addressed dataset snapshot under
`var/snapshots/<dataset_sha256>/`, so `crosscheck verify` can still re-run an old
receipt after the live source data changes. Retention is bounded to the 10 newest
unreferenced snapshots, while every snapshot hash referenced by a sealed receipt is
protected from pruning.

No API key is needed. With `CROSSCHECK_MODEL_BASE_URL` (+ key) set, the same agents use any
OpenAI-compatible model endpoint instead of the built-in deterministic policy. To see that
online path end to end without a key, run the clearly labelled loopback simulation:
`python scripts/online_demo.py` (real HTTP gateway + scripted responses, `model_mode: online`,
`claim.corrected`, sealed `model_derivation` re-executed on challenge copies).

`--dataset` accepts a directory of CSVs, a CSV file (which selects its directory - a
dataset is a set of tables), a **Parquet** file or directory of `*.parquet` files (file
stems become table names and the demo export has the exact same
dataset SHA-256), a **SQLite database** (`.db`, `.sqlite`, `.sqlite3`) or a **DuckDB
database** (`.duckdb`, `.ddb`) - an existing warehouse is read,
without an export step.
Uploads support both built-in packs and metric contracts - configured by env file **or registered at runtime** from the console's **Define a metric** control / `POST /api/metrics/contracts` (validated, persisted in `<data_dir>/metric_contracts.json`, and reloaded on restart).

## The run you will see

The seed warehouse (620 orders, 1,518 item rows, 160 refunds) contains a classic
many-to-one join hazard. The first query joins refunds before aggregating:

| | Analyst (SQL, join-first) | Verifier (row-level) |
| --- | ---: | ---: |
| Net revenue | **$115,722.63** | **$97,653.58** |
| Rows produced | 150 | 131 item rows |
| Orders with multiple refunds | - | 8 |

The adjudicator's ruling, generated from those artifacts:

> Your total $115,722.63 matches the naive join value exactly. The join produced 150 rows
> from 131 item rows across 8 orders with multiple refunds (e.g. O-1137: 4 item rows x 2
> refunds). Every refund duplicates every item row of its order, so both the item sum and
> the refund sum are inflated. Pre-aggregate order_items and refunds to one row per order,
> then combine.

The retry lands on $97,653.58 and the independent method agrees. These numbers are
computed from the shipped seed data - nothing in this README is hand-entered.

The same protocol runs on other metrics, and each one has its own classic hazard:

| Question (Q3, enterprise) | First method | Independent | What went wrong |
| --- | ---: | ---: | --- |
| Net revenue | $115,722.63 | $97,653.58 | the refund join inflated both the item and the refund sums |
| Order count | 150 | 55 | `COUNT(*)` counted joined rows, not orders |
| Average order value | $771.48 | $1,775.52 | an inflated numerator over an inflated denominator |
| Refund rate | 5.55% | 3.72% | the join inflated both refunds and gross items before dividing |

Four warehouse metrics, four different bugs, one acceptance rule: a second method must
reproduce the number.

**A second metric pack** covers a subscription business (`data/demo-saas`: accounts, a
subscription *history*, users). MRR is point-in-time, but the subscriptions table is
append-only, so summing it counts an account once per historical row. The independent
method takes the latest row per account: for enterprise accounts the naive query says
**$78,219.77** and the evidence says **$44,004.82** across 49 accounts, 25 of which have
more than one row. A temporal bug, not a join - the same protocol catches both.

## Architecture

```mermaid
flowchart LR
  UI[Web console] --> API[FastAPI]
  API --> ORCH[Orchestrator]
  ORCH --> PROTO[Protocol state machine]
  ORCH --> AGENTS[Planner / Analyst / Verifier / Adjudicator]
  AGENTS --> GW[Model gateway: OpenAI-compatible or offline policy]
  AGENTS --> TOOLS[Tool sandbox: read-only SQL + row-level recompute]
  PROTO --> EVENTS[(Event log: append-only, hash-chained)]
  TOOLS --> ART[(Artifacts: content-addressed)]
  EVENTS --> SSE[SSE stream] --> UI
  ART --> RECEIPT[Sealed receipt]
```

- **State is the event log.** Every step is hash-chained; run state and the receipt are
  projections that can be rebuilt, which is what makes replay and resume possible.
- **The model is a boundary, not the system.** Any OpenAI-compatible endpoint can power the
  agents; the protocol, tools and evidence stay identical.
- **Guardrails are structural.** Read-only SQL with an allowlist, row and time
  limits; schema-validated agent output with one repair; per-run model/tool/token/wall
  budgets with a circuit breaker.

## Production surface

- **Dataset registry + self-serve metrics**: `POST /api/datasets` accepts CSV, Parquet or mixed
  uploads and returns the dataset's supported metrics. Validation includes a name allowlist,
  size and row caps, required columns, numeric/date checks and actionable 422s. With
  `CROSSCHECK_METRIC_CONTRACTS` configured, or a contract registered at runtime from the
  console / `POST /api/metrics/contracts` (validated all-or-nothing, persisted, and
  reloaded by the API, CLI and MCP in new processes), schemas matching a declared
  contract can be uploaded, queried and verified without editing package code.
  Upload validation checks the contract's filter columns, join columns, numeric fields
  and ISO `created_at` dates. `GET /api/metrics/contracts` lists active declarations;
  registration is gated like dataset mutations (token or
  `CROSSCHECK_ALLOW_LOCAL_DATASETS=1`) and is denied to dataset-scoped tokens. A
  duplicate dataset name returns `409` unless `overwrite=true` is passed explicitly
  (console shows an **overwrite** checkbox). Pick a dataset in the console or via the API.
- **Self-serve control totals**: `POST /api/reconciliation/totals` / console **Set
  control total** binds a dataset/metric/filter slice to an operator-supplied number
  (persisted runtime, overriding the env file; gated the same way). A mismatch blocks
  publication with an accurate source label; receipt verification adds
  `reconciliation.external`. Verified live on uploaded data: wrong total `3.00` →
  escalation for `run_88abc47cda50`; corrected `2.00` → `run_eb0cbd327631` completed at
  2 deals, 21/21 stored and 18/18 portable. An accepted receipt seals the
  `reconciliation_expected` total that applied when issued: later control-total edits
  affect new runs, not old evidence (legacy receipts without the sealed field simply do
  not carry `reconciliation.external`).
- **Self-contained verification bundles**: `GET /api/runs/{id}/bundle` (and the
  console **Download bundle** button) returns a zip containing `receipt.json`, the
  immutable `data/*.csv` snapshot the receipt sealed, `metric_contracts.json` for a
  declared metric, and a README with the exact command. An auditor can extract it and
  run `crosscheck verify receipt.json --dataset data` in a fresh process with no run
  database, network, or model key (tested end-to-end, including a custom-contract run
  after its uploaded dataset was deleted).
- **Fail-closed model boundary**: by default (`CROSSCHECK_MODEL_FALLBACK=none`) a
  failed model aborts the run with no answer. Setting `CROSSCHECK_MODEL_FALLBACK=policy`
  opts into an explicit offline-policy fallback, recorded as `model_mode=online-fallback`
  in the sealed receipt so it never pretends a model answered.
- **Stateless verification**: `POST /api/verify` accepts one receipt or an array and
  returns per-receipt checks without needing the run database (parity with
  `crosscheck verify --json` and MCP `verify_receipt`).
- **Roles and identity**: `CROSSCHECK_TOKENS="label:role:token[@dataset1|dataset2],..."`
  adds named `admin` / `analyst` / `reader` principals, optionally scoped to specific
  datasets (runs, run reads/verify, dataset listing and stateless verify all enforce
  the scope; scoped tokens cannot create or delete global datasets). Each API run
  records its `actor` in `run.created`, and `GET /api/whoami` reports the caller and
  scope. This is per-dataset access scoping in one shared workspace, not separate
  tenant storage.
- **Operability**: request ids and timing headers on every response, security headers and
  a strict CSP, per-client rate limiting on mutations, optional bearer auth, and
  Prometheus/JSON metrics at `/api/metrics` and `/api/stats`.
- **History**: every run is listed at `/runs` and can be replayed from its event log.
- **Zero-setup demo**: Docker Compose, seed data, and a console that shows value in ten
  seconds.
- **An MCP server**: `crosscheck mcp` exposes `ask_data`, `verify_receipt` and
  `list_datasets`. Multi-part `ask_data` results include `parts` and, when applicable,
  `ranking` or `comparison`. See
  [`docs/mcp.md`](docs/mcp.md).
- **A Python SDK**: `crosscheck.client.Client` covers runs, datasets, receipts,
  verification and resume. See [`docs/sdk.md`](docs/sdk.md).
- **Crash-safe runs**: the event log is a write-ahead log, and `crosscheck resume <run_id>`
  continues a killed run from where it stopped (covered by a test that crashes mid-challenge).
  On server startup, any non-terminal run left by an interrupted process is reconciled
  from its WAL automatically; corrupted chains and changed datasets fail closed.
- **Offline performance**: the [HTTP load test](docs/LOADTEST.md) measured a **622 ms**
  median from POST to terminal status at concurrency 5, with 60/60 receipts verified.
  The [in-process benchmark](docs/BENCHMARK.md) excludes HTTP and dataset generation.
  See [SQLite scaling](docs/SCALE.md) and the [paired backend benchmark](docs/DUCKDB.md)
  for time and peak memory as distinct measurements.

## Why this is not self-consistency (or an LLM judge)

| Common pattern | What it actually does | What Crosscheck does instead |
| --- | --- | --- |
| Self-consistency | Samples the *same* model several times and votes | Requires a **different method** (SQL vs row-level Python), enforced by the protocol |
| LLM-as-judge | A model reads prose and gives an opinion | The adjudicator rules on **artifacts** - row counts, hashes, two computed values |
| "Agent debate" | Agents chat until they converge | A typed state machine with invariants; convergence is not acceptance |
| Retry on error | Repeats the same call | Retries with a **targeted critique** derived from the disagreement |
| Logging/observability | You watch what happened | Acceptance is gated on independent reproduction; the receipt is re-runnable |

## Sponsor technology: Adaption Labs

The prize includes Adaption Labs infrastructure credits for synthetic data and custom model
deployment. Crosscheck produces exactly the data such a loop needs: every adjudicated
dispute is a labelled example - question, wrong claim, independent evidence, critique,
corrected query - with provenance hashes.

`crosscheck export-training --db crosscheck.db --out training.jsonl` emits one JSON row per
dispute, ready for a later adapter refresh. The loop is: agent fails -> protocol catches it ->
the failure becomes verified training data -> the model improves where it actually failed.
Adaption Labs' infrastructure is a prize, not a dependency: no API key is required to run
anything here, and the model gateway can point at it when one is available.

## The receipt

Every accepted answer is sealed with both methods, both artifact hashes, the dataset hash
and an event digest. Verification re-executes each method:

```
[PASS] seal: receipt hash ...
[PASS] dataset: expected 1c0eb393dea4297e...
[PASS] rejected[0].sql.value: expected 115,722.63, got 115,722.63
[PASS] rejected[1].recompute.value: expected 97,653.58, got 97,653.58
[PASS] accepted[0].sql.hash: ...
[PASS] accepted[0].sql.value: expected 97,653.58, got 97,653.58
[PASS] accepted[1].recompute.hash: ...
[PASS] accepted[1].recompute.value: expected 97,653.58, got 97,653.58
[PASS] methods: accepted methods: sql, recompute (need sql and recompute)
[PASS] agreement: accepted values span 0.00
[PASS] rejected.disagrees: 1 of 2 rejected step(s) differ from the answer 97,653.58
[PASS] rulings: 1 ruling(s) explain 2 rejected step(s)
[PASS] answer: answer 97,653.58 vs evidence 97,653.58

RECEIPT VERIFIED
```

The receipt also carries the **rejected attempt and the adjudicator's ruling**, and
verification re-executes the rejected steps and checks that a ruling with a critique is present.
Point it at a different dataset and the `dataset` check fails before any number is trusted.

## Tech stack, and why

| Choice | Reason |
| --- | --- |
| Python 3.11+ | The agent/ML ecosystem, and readable protocol code |
| FastAPI + uvicorn | Small surface, typed, ships OpenAPI, one process serves API + UI |
| SQLite | Zero-setup durability for the event log and projections; a judge can run it anywhere |
| DuckDB | Default read-only analytics engine for the CLI and API |
| Pydantic v2 | Agent outputs are contracts; validation errors are fed back to the model |
| Vanilla ES modules + CSS | No build step, fast to load, nothing to break in a judge's browser |
| Docker Compose | One command, one service, no external dependencies |

## Engineering quality

- **953 tests collected** and **93% line coverage** (`make coverage`, measured 2026-12-26;
  model gateway: 98%). This figure requires the optional
  Postgres + signing extras and the local PostgreSQL test database; without optional
  extras/database the skipped tests make a plain install report ~90%. Tests cover protocol invariants, event tamper detection, sandbox escapes, the
  fan-out reconciliation, the agent repair loop, the LLM path end to end with a scripted
  gateway, the HTTP API, and a full disputed run.
- `ruff` and `mypy` clean, CI runs lint, typecheck, test (3.11/3.12) and a container smoke test.
- One command runs the same checks locally and in CI: `bash scripts/verify.sh`
  (lint, types, tests, a protocol run with receipt verification, and the MCP server).
- CI: [`.github/workflows/ci.yml`](.github/workflows/ci.yml)

## Declaring a metric

A metric is one declaration, not edits across the package:

```python
from crosscheck.metrics import MetricDefinition, register_metric

register_metric(MetricDefinition(
    name="units",
    label="Units sold",
    unit="items",
    tables=frozenset({"orders", "order_items", "refunds"}),
    # the ordinary mistake: count joined rows
    first_pass_sql=lambda f: (
        "SELECT COUNT(*) AS units FROM order_items oi "
        "JOIN orders o ON o.order_id = oi.order_id"
    ),
    # the fix: one row per order
    verified_sql=lambda f: (
        "SELECT COUNT(*) AS units FROM "
        "(SELECT order_id FROM order_items GROUP BY order_id)"
    ),
    # a different engine and algorithm, not a copy of the SQL
    independent=lambda ds, **f: {
        "method": "recompute", "metric": "units",
        "value": float(len({i["order_id"] for i in ds.table("order_items")})),
    },
    keywords=("units", "items sold"),
))
```

The planner routes the metric to the pack that supports its tables, the analyst uses
its SQL, the verifier uses the independent method, and the receipt verifier re-executes
both. The two methods still have to be written - independence cannot be declared, only
implemented - but nothing else in the package changes. `tests/test_metric_extension.py`
runs a declared metric end to end.

For a **new schema without any Python**, put the same declaration in a JSON contract
and set `CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json` - or register it at
runtime in the console's **Define a metric** control / `POST /api/metrics/contracts`
(see [`docs/METRIC_CONTRACTS.md`](docs/METRIC_CONTRACTS.md)). A contract declares
its tables, SQL template(s), a safe Python row-walk independent method, keywords and
status vocabulary; it gets the same protocol, challenge-copy lineage check and
receipt verification as the built-ins. See [`docs/METRIC_CONTRACTS.md`](docs/METRIC_CONTRACTS.md)
and `tests/test_metric_contracts_config.py` (a complete third-party `tickets` schema).
Keep the contract configured for both `run` and `verify`:

```bash
export CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json
crosscheck run "How many open tickets in Q3 for enterprise customers?" --dataset data/tickets-demo --json > tickets.json
crosscheck verify tickets.json --dataset data/tickets-demo --json
# Verified answer: 4 tickets - grouped/ranking questions work on this schema too
crosscheck run "What were the support hours in Q3 for smb customers?" --dataset data/tickets-demo
# Verified answer: 8.50 hours
```

By default the CLI/API materialize datasets into a hash-keyed DuckDB file. Set
`CROSSCHECK_DUCKDB=/path/to/warehouse.duckdb` to point at an existing DuckDB
warehouse instead, or `--sqlite` / `CROSSCHECK_AUTO_DUCKDB=0` to force SQLite.

For a live [PostgreSQL warehouse](docs/POSTGRES.md), install `pip install '.[postgres]'`
and set `CROSSCHECK_POSTGRES_DSN`. Both PostgreSQL and DuckDB run the SQL method,
randomized challenge copies and built-in challenge recomputation in the database.
Custom declared metrics still use their Python `independent` row walk.

Mutation testing backs the rules that matter: `scripts/mutate.py` injects 133 faults
into the protocol, the receipt verifier, the resume path, the metric registry, the
SQLite source, dataset-path containment, receipt signing, intent parsing, the no-data
guard, the multi-part runner (CLI and API) and the API auth gate (dropped invariants,
always-true checks, swapped method mapping, a registry the consumers ignore, a
database seed ignored, an unchecked dataset path, an unverified signature, a relative
date allowed, only the first named metric kept, the planner not splitting, only the
first part run, a later part skipped after an escalation, a status filter dropped by
one method, reads left open) and requires the suite to fail for each. 123 are killable
and all 123 are killed; the other 10 are equivalent (a redundant guard already
enforces the same rule), documented in `scripts/mutate.py`.

The rigorous queries run against the same constructed truth in both SQLite and DuckDB.
A shadow-mode evaluation (`scripts/evaluate.py`, results in `docs/EVALUATION.md`) runs
the protocol on plan-built datasets and counts false accepts: 400 runs, every dispute
caught and resolved, **0 accepted wrong answers** (95% upper bound 0.75%).

## Repository layout

```
src/crosscheck/     protocol, orchestrator, agents, tools, llm, api, cli, receipts
examples/           runnable SDK and MCP examples
tests/              unit, integration and end-to-end tests
web/                console, landing page and docs (no build step)
data/demo/          the seed warehouse (CSV)
docs/               brief, product spec, architecture, design, ADRs, research, demo assets
scripts/            video capture and assembly, card rendering
submission/         the Devpost write-up draft
```

## Docs

- `README.md` - this file
- [`docs/PRODUCT_SPEC.md`](docs/PRODUCT_SPEC.md) - problem, user, workflow, scope cut line
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) - diagrams, data model, trust boundaries
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) - every environment variable, roles, auth, Docker, hosting
- [`SECURITY.md`](SECURITY.md) - threat model, sandbox guarantees, disclosure policy
- [`docs/DUCKDB.md`](docs/DUCKDB.md) / [`docs/POSTGRES.md`](docs/POSTGRES.md) / [`docs/SCALE.md`](docs/SCALE.md) - backends and measured scale
- [`docs/METRIC_CONTRACTS.md`](docs/METRIC_CONTRACTS.md) - third-party schemas as JSON (with `data/tickets-demo`)
- [`docs/ONLINE_DEMO.md`](docs/ONLINE_DEMO.md) - the live free-model run and the scripted loopback online-path demo
- [`docs/DESIGN.md`](docs/DESIGN.md) - visual direction and motion
- [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) - the demo script, beat by beat
- [`docs/challenge-brief.md`](docs/challenge-brief.md) - the hackathon rules, quoted
- [`docs/adr/`](docs/adr) - architecture decision records
- [`docs/SCENARIOS.md`](docs/SCENARIOS.md) - three ten-second proofs: fan-out caught, agreement blocked by a ledger, tamper lab
- [`docs/FAQ.md`](docs/FAQ.md) - the questions a judge would ask, answered
- [`docs/REPRODUCE.md`](docs/REPRODUCE.md) - how to reproduce every number
- [`docs/BENCHMARK.md`](docs/BENCHMARK.md) - measured latency and throughput
- [`docs/LOADTEST.md`](docs/LOADTEST.md) - HTTP load test of the running service
- [`docs/mcp.md`](docs/mcp.md) - using Crosscheck as an MCP tool
- [`docs/sdk.md`](docs/sdk.md) - the Python client
- [`docs/PROGRESS.md`](docs/PROGRESS.md) - build log, decisions, open risks
- Web docs: `web/docs/` (Overview, Getting started, Concepts, Architecture, Reference, Tutorial)

## Known limitations

Stated plainly, because an honest demo beats a polished claim:

1. **Model dependence is optional and labelled - and the model's role is bounded.** The
   hero cut and the Pages replay use a real live run of a free model
   (`run_31960e12fefa`, `model_mode: online`): the model plans and writes SQL, the protocol
   binds its stated claim to the SQL artifact (`0.0` corrected to `$97,653.58`), and the
   verifier's independent recompute agrees on the first pass. The dramatic fan-out dispute
   (`$115,722.63` vs `$97,653.58`) is the deterministic offline policy's scenario, shown in
   the badge-labelled walkthrough and sample receipt - not a mistake the live model made.
   The protocol's deterministic checks (schema, metric contracts, artifact binding,
   independent recompute, challenge copies) decide what is published; they are the
   product, and the model is a replaceable proposer. Provider availability and free-tier
   quotas are outside our control.
2. **What a receipt proves - and what it does not.** Re-verification re-executes both
   accepted methods and every rejected step against the dataset, binds the question to the
   metric/filters, and requires `attempts`, rejected steps and rulings to agree. Receipts
   served by the live workspace are **Ed25519-signed** (public key:
   `config/receipt-public-key.pem`): editing the body, stripping the rejected attempt,
   lowering `attempts`, changing `run_id`/`events_hash` or faking `model_mode` and
   re-sealing breaks the `signature` check. Verification derives the algorithm from the
   trusted key (an Ed25519 public key never accepts an HMAC claim), and a stripped
   `definition` fails `definition.bound`/`definition.approved`. Unsigned receipts (local
   offline runs) verify only the data + methods; `model_mode`/`assurance` are sealed
   claims flagged `provenance_checked: false` in `/api/verify`. Verifying against the stored run
   (`/api/runs/{id}/verify` or `crosscheck verify --db`) also checks the event hash chain
   and model provenance. For unsigned receipts the seal is only a checksum, so the real
   defence is re-execution; CLI verification prints a provenance advisory when a receipt
   is unsigned and no event database was supplied.
3. **Both methods were written by the same author.** They are structurally independent -
   the agent's SQL is checked against a canonical recompute (a Python row walk with no
   joins on SQLite and for custom metrics; a separate aggregation query in DuckDB for
   built-ins) - but they share one author and one definition, so they are not
   independently sourced.
4. **Two built-in packs ship** (warehouse: revenue, order count, AOV, refund rate; SaaS:
   MRR from a subscription history), with user-declared JSON metric contracts for new
   schemas (including `ratio` and `difference` derived metrics). The SQL method,
   table-read checks and challenge copies
   run by default in a hash-keyed read-only DuckDB database (`crosscheck benchmark`
   measures 3.1 s / 338 MB vs 31.1 s / 457 MB SQLite on 50k orders).
   `CROSSCHECK_POSTGRES_DSN` runs the same pushdown inside a live PostgreSQL database
   (`docs/POSTGRES.md`); `--sqlite` forces the in-memory path. Contracts can be loaded
   from env or registered at runtime from the console / `POST /api/metrics/contracts`
   and persisted; verified live on uploaded `live-deals-demo` CSV (`run_03cdbb459692`,
   2 deals, 20/20 with event log). The review sandbox enables local uploads/contracts on
   its disposable instance; production should set `CROSSCHECK_API_TOKEN`.
5. **The live URL** lives while the review sandbox runs; Docker Compose is the durable path.
6. **Single workspace deployment.** Auth is optional; when `CROSSCHECK_API_TOKEN` is set it
   covers every `/api` route (health excepted, and the SSE stream may pass `?token=`
   because EventSource cannot set headers); `CROSSCHECK_READ_TOKEN` adds a scoped
   read-only role (GET and receipt verification only). `CROSSCHECK_TOKENS` adds named
   multi-user roles (`label:role:token[@dataset1|dataset2]`, with role `admin`,
   `analyst` or `reader`) with constant-time token matching and optional per-dataset
   access scopes; each authenticated run records its `actor` in `run.created`, and
   `GET /api/whoami` reports the principal. Roles share one workspace and storage -
   scopes restrict API access, not physical tenant isolation - and load numbers come
   from one 4-vCPU box (`docs/LOADTEST.md`).
7. **Net revenue is booked revenue by default.** Every order row counts regardless of
   `status`; a question that names one (`completed`, `cancelled`, `refunded`) filters
   both methods. The default is pinned by a contract test so the definition cannot
   drift silently. A refund attached to an order with no item rows is ignored by both
   methods (an order is a row with items) and reported as `refunds_without_items` in
   the evidence.

## What this cannot catch

Stated because the protocol's value depends on knowing its edges:

- **A shared wrong definition.** Both methods were written by the same author against
  the same semantics; a wrong business definition (what counts as revenue, which
  status, refund timing) passes both. The receipt now seals a versioned
  `definition` (e.g. `revenue:booked-all-statuses-v1`) so an auditor can see the
  definitions pinned, and `CROSSCHECK_APPROVED_DEFINITIONS` lets the
  dataset owner pin which definitions their verifier will accept. To bind
  acceptance to an **externally owned** source of truth, set
  `CROSSCHECK_ORACLE_DATASET` to a separately extracted CSV/SQLite dataset so
  acceptance and receipt verification must also agree with an independent
  recomputation over that oracle (`oracle_sha256`, `oracle.source-agrees`), with
  `CROSSCHECK_REQUIRE_ORACLE=1` to fail closed when no oracle is configured, and
  `CROSSCHECK_ORACLE_PG_DSN` for a separate PostgreSQL database as oracle, plus
  a sealed `assurance` field distinguishing `same-snapshot` from
  `independent-source` verification (`scripts/verify.sh` exercises the oracle path
  with a clearly labelled reformatted demo fixture, not an external GL), and
  `CROSSCHECK_RECONCILIATION` to a JSON file of operator-supplied GL/ledger control totals keyed
  by dataset hash, metric and filters: a matching total that disagrees with the
  answer makes the run escalate without a receipt, and an accepted receipt seals the
  applied `reconciliation_expected` total which `verify_receipt` (CLI, API, MCP)
  re-checks as `reconciliation.external`. Runtime control totals can also be set via
  `POST /api/reconciliation/totals` / the console; later edits affect new runs, not
  already-issued receipts. No such external oracle is shipped here, so without
  operator-supplied totals the shared-definition blind spot remains; the
  construction-known oracle, the second SQL engine in tests and mutation testing
  mitigate it but do not cure it.
- **A misparse no rule covers.** The parser refuses what it does not understand, but a
  phrasing it silently maps to the wrong metric or period is agreed on by both methods.
- **A wrong model interpretation.** The model writes the SQL; the protocol checks that
  the query's result is reproduced, not that the query answers the question.
- **A forger with write access.** The receipt hash is a checksum, not a signature.
  Verification re-executes the steps, but someone who can rebuild a valid receipt for a
  correct answer is indistinguishable from the original run. Signing is optional:
  HMAC by default, Ed25519 when an Ed25519 key is configured.
- **A compromised host or dataset.** The hash chain detects edits, not a full rewrite
  by someone who controls the store.
- **Scale.** The SQLite path holds the whole dataset in memory. The default DuckDB
  path avoids per-probe Python snapshots for built-in metrics; one baseline
  snapshot is still materialised to hash the recompute artifact.

## Roadmap

- More tool pairs beyond SQL + recompute (HTTP API vs recorded fixtures, code vs differential tests).
- Streaming Python recompute so DuckDB
  pushdown no longer needs a Python snapshot.
- Tenant isolation, persistent artifacts in object storage, and receipt sharing.
- A trained adjudicator adapter using exported dispute data.

## License

Apache-2.0. See [LICENSE](LICENSE). Third-party components (three OFL fonts and the
Python dependencies) are disclosed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
