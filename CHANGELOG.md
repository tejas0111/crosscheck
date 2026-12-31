# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning: SemVer.

## [0.2.0] - 2026-12-31

### Added

- **`external_truth` field on receipts**: new receipts seal an explicit
  `external_truth: true` only when they bind independent external evidence — an
  independent oracle dataset/database (`oracle_sha256`) or an applied operator-supplied
  control total (`reconciliation_expected`) — and `external_truth: false` for
  same-snapshot-only runs. The explicit value is part of the sealed/signed hash body, so
  flipping it invalidates the seal or signature; verification also rejects an explicit
  value that disagrees with the sealed evidence (`external_truth.consistent`). Legacy
  receipts without the field derive the guarantee from their sealed oracle/control
  evidence instead of defaulting to `false`. Surfaced consistently in receipt JSON,
  `GET /api/runs/{id}`, both verification endpoints, CLI, console events
  (`receipt.issued`), SDK `RunResult`, bundles/reports and docs. An operator control
  total is operator-supplied external truth; the bundled synthetic demo fixture remains
  labelled.
- **One-command external-oracle demo**: `python scripts/oracle_demo.py` stages the
  clearly labelled synthetic oracle fixture, runs with `require_oracle=True`, prints
  `assurance: independent-source`, the sealed oracle hash and `RECEIPT VERIFIED`;
  covered by `tests/test_oracle_demo.py` and documented in README, JUDGE_PACK and
  SCENARIOS scene 4. Production points `CROSSCHECK_ORACLE_DATASET` /
  `CROSSCHECK_ORACLE_PG_DSN` / runtime `/api/oracle` at its own independent extract.
- **Configurable absolute + relative tolerance policy**: new
  `CROSSCHECK_ABS_TOLERANCE` (default `0.01`) and `CROSSCHECK_REL_TOLERANCE_BPS`
  (default `0`, basis points where 1 bp = 0.01%) control numeric agreement with the
  rule `|a-b| <= max(abs, rel_bps/10000 * max(|a|,|b|)) + 1e-9`. The same
  `TolerancePolicy` now drives the protocol accept/dispute invariant, verifier,
  adjudicator, SQL derivation probes, reconciliation/oracle checks and receipt
  verification/recompute. New receipts seal `tolerance`, run records /
  `run.created` / `/api/health` expose it, bundles emit the matching verify env,
  and legacy receipts/sample receipts without the field keep the original 0.01
  absolute rule. Invalid, unauthenticated or mismatched custom verification policies
  fail closed instead of silently widening tolerance; legacy/default receipts still
  verify when the verifier environment changes. (`src/crosscheck/tolerance.py`,
  `tests/test_tolerance.py`, README, docs/DEPLOYMENT.md, .env.example)
- **SDK report/bundle helpers**: `Client.report(run_id)` returns the HTML audit report
  and `Client.bundle(run_id)` returns the verification-bundle zip bytes, tested against
  a real uvicorn server. (`tests/test_client.py`, `docs/sdk.md`)
- **Audit report endpoint + console link**: `GET /api/runs/{id}/report` serves the same
  escaped audit report as HTML (with `Cache-Control: no-store`), `crosscheck report
  <run_id> --out report.html` renders it from the CLI, and the console shows an
  **Audit report** link as soon as a receipt is issued.
  (`tests/test_metric_contracts_api.py`, `tests/test_cli_report.py`)
- **Self-contained audit report in bundles**: `GET /api/runs/{id}/bundle` now includes
  an escaped, print-friendly `report.html` summarizing the verified answer, sealed
  hashes, accepted/rejected methods, adjudicator ruling and the exact verify command,
  alongside `receipt.json`, the CSV snapshot, contract/oracle folder and `README.txt`.
  (`tests/test_bundle_report.py`)
- **Automatic receipt verification in the console**: when `receipt.issued` arrives,
  the console immediately calls `POST /api/runs/{id}/verify` and renders every
  PASS/FAIL check plus `RECEIPT VERIFIED` / `RECEIPT INVALID`, so a judge sees the
  proof next to the answer without clicking anything. The manual button shares the
  same `runVerify()` path and stale responses are ignored if the run changes.
- **Self-hosted API reference**: `GET /api/docs` now renders the live OpenAPI schema
  from `/assets/api-docs.js` and `/assets/api-docs.css` (same-origin, no CDN), because
  the strict CSP blocked FastAPI's default externally-hosted Swagger UI assets. The
  page has a path/method filter, request/response summaries and is mobile-friendly;
  `/api/openapi.json` is unchanged. (`tests/test_robustness_audit.py`)
- **Event brief**: [`docs/brief.md`](docs/brief.md) records the official source links,
  criteria/weights, deliverables, deadline and the duplicate-weight/eligibility
  assumptions used while building the submission.
- **Public judge pack and FAQ**: [`docs/JUDGE_PACK.md`](docs/JUDGE_PACK.md) (two-minute
  orientation, rubric map, honest limits) and [`docs/FAQ.md`](docs/FAQ.md) are now in the
  repository and linked from the README documentation index.
- **Runtime operator oracle**: `GET/POST/DELETE /api/oracle` nominates an uploaded dataset
  as the workspace's independent oracle without a restart (persisted in
  `oracle.json` in the workspace state directory, reloaded before each run, honoured by API verification,
  bundles include `oracle/*.csv` and the matching verify command). `/api/health` reports
  `oracle_configured`, `assurance_policy` and `declared_metrics`.
- **Signed refusal records**: escalated runs now expose `GET /api/runs/{id}/refusal`, a
  sealed (Ed25519-signed with the issuer key) record of why nothing was published -
  question, dataset hash, reason, attempts, verdicts and event-chain hash, never an
  answer. `crosscheck verify refusal.json` checks it (`tests/test_refusal_record.py`),
  and the runs page links it for escalated rows.
- **Real online-model evidence**: `scripts/model_evidence.py` summarises every recorded
  online-model run and re-verifies each downloadable bundle locally. Committed report:
  `docs/MODEL_EVIDENCE.md` (25 top-level online runs: 23 completed + 2 escalated (receiptless);
  9 offline-policy top-level and 24 child runs excluded from the top-level count; all
  23/23 completed receipts/bundles `RECEIPT VERIFIED` re-verified locally; 2 escalated
  runs each have 4 `model.called` events from the retry path, building a 12-month revenue
  trend from 12 separately verified monthly receipts).
- **Managed-container portability**: `crosscheck serve` listens on `$PORT` when set
  (default 8000), the Docker healthcheck follows it, and `railway.json` plus a Railway
  section in `docs/DEPLOYMENT.md` cover a persistent `/data` volume and environment.
- **Pages film page** embeds the 2:07 technical walkthrough next to the 80 s cut (captions
  synced with `docs/demo/`), and the getting-started guide adds a five-minute hosted
  verification path.
- **Five built-in metrics**: Net revenue (`revenue`), `order_count` and average order value
  (`aov`) each have a naive query and an independent row-level check for join fan-out,
  joined-row counting or both. `refund_rate` shows how join fan-out distorts a ratio:
  5.55% naive vs 3.72% verified in the Q3 enterprise demo. The SaaS dataset adds monthly
  recurring revenue (`mrr`). Claims, displays (`55 orders` vs `$97,653.58`), adjudicator
  critiques and receipt inputs reflect the metric. Console examples and tests cover
  disputes and reconciliation.
- **Declarative metrics**: JSON contracts support `count`, `sum`, `avg`, `ratio` and
  `difference`. Contracts that share tables load as one pack. `data/tickets-demo` and
  `config/metrics.example.json` demonstrate Q3 results: 4 open enterprise tickets, 8.50
  SMB support hours, grouped counts of 4/3/2 and rankings.
- **Multi-part questions**: Relative periods use the dataset's latest date. Group by
  segment, region or status, rank results (`ranking.computed`), or compare periods (Q2
  to Q3) or entities (enterprise vs SMB). Monthly trends emit `series.computed` only when
  all 12 monthly points verify.
- **Receipts and model evidence**: Receipts include the rejected attempt and adjudicator's
  ruling. `crosscheck verify` replays the rejected method and re-verifies the exact metric
  that produced the answer. Online runs can seal a model-proposed, read-only second
  derivation as `model_derivation`. `verify_receipt` re-executes it
  (`model.derivation-reexecuted`). Fallback to the offline policy records `model.fallback`.
  `scripts/online_demo.py` and `docs/ONLINE_DEMO.md` provide a scripted loopback
  simulation of the online path.
- **Datasets and execution**: Dataset registry, validated CSV uploads, console dataset
  selection and run history. Parquet datasets accept a `.parquet` or `.pq` file or a
  directory of tables. `POST /api/datasets` accepts Parquet and mixed CSV/Parquet uploads,
  bounds decoding, detects duplicate tables and returns supported metrics. Live PostgreSQL
  query pushdown and a SQLite `temp_store=MEMORY` guard.
- **API and access control**: `CROSSCHECK_TOKENS` accepts `label:role:token[@dataset1|dataset2]`
  for admin, analyst and reader roles with dataset scopes. `GET /api/whoami` reports the
  caller's identity, and `run.created` records the actor. `POST /api/verify` verifies a
  single receipt or batch without storing state. Readers and analysts can use it.
  `crosscheck mcp` exposes `ask_data`, `verify_receipt` and `list_datasets` over stdio
  JSON-RPC, with tests for framing and every tool. The Python SDK (`crosscheck.client`)
  has an integration test against a live Uvicorn server.
- **Run management and benchmarks**: `crosscheck list` and `crosscheck show <run_id>`
  inspect stored runs. `crosscheck resume` and `POST /api/runs/{id}/resume` resume from
  the event log, tested after a mid-challenge crash. `crosscheck verify-chain` checks
  stored event hash chains. `crosscheck verify-all` audits all stored receipts against
  their dataset snapshots. `crosscheck benchmark` measures SQLite, DuckDB and PostgreSQL.
  `scripts/bench.py` reproduces the full disputed-run benchmark in `docs/BENCHMARK.md`.
- **Operations and project tooling**: Middleware adds request IDs, timing, security headers,
  CSP, rate limiting, optional bearer authentication and Prometheus/JSON metrics.
  `robots.txt`, a request-aware sitemap, Open Graph tags with an injected base URL and a
  custom 404 page. Deployment guide, pre-commit hooks, Dependabot, CodeQL, EditorConfig
  and gitattributes.

### Changed

- **Question handling**: The parser normalizes phrasing such as "What's…", "tell me…",
  "during", "place" and "bring". It still refuses median, forecast, future-period and
  percentage questions. MCP `ask_data` now runs multi-part questions and returns `parts`,
  `ranking` and `comparison` as applicable. The MCP `verify_receipt` interface is unchanged.
- **CLI and console**: `crosscheck verify` accepts one receipt or a JSON array, supports
  structured `--json` output and loads declared contracts. Repeated `load_contracts` calls
  are idempotent. `crosscheck run` shows the period, ranking, parsed comparison, series
  and assurance in human-readable output. `/api/runs/{id}` exposes `comparison`, `series`,
  `escalation` and `failure`. The console displays comparisons, series and the reason for
  escalation.
- **DuckDB** is now a core dependency. Automatic query pushdown uses a hash-keyed cache
  in `var/duckdb`. Opt out with `--sqlite` or `CROSSCHECK_AUTO_DUCKDB=0`.
- **Tolerance provenance and verification trust**: `tolerance.provenance` now fails
  closed on missing (non-legacy), non-object or invalid `run.created` tolerance data;
  unsigned resealed receipts can no longer self-authorize a widened tolerance; bundle
  verify commands preserve exact float precision; resume uses persisted tolerance and fails
  closed on corrupt config instead of silently downgrading.
- **Quickstart install commands**: `docs/JUDGE_PACK.md` and `docs/REPRODUCE.md` now
  install `.[dev,signing]` like the README, so signed-receipt tests pass on a fresh
  clone.
- **`/demo/` replay page on the backend**: the landing footer's Replay link (and the
  sitemap) now resolve on the live service as well as GitHub Pages, serving
  `web/demo.html` instead of a 404.
- **Console replay actions fixed**: replaying a stored run now sets the console's run
  identity, so Verify, Copy JSON, Download bundle and the new Audit report link all act
  on that run (including automatic verification after `receipt.issued`). The runs page
  adds a direct **Report** link for every completed run.
- **SSE cache hardening**: event streams now send `Cache-Control: no-store` so
  `?token=` EventSource credentials are not stored in shared caches.
- **Bounded upload reads**: `POST /api/datasets` reads multipart files with a strict
  remaining byte budget instead of loading an arbitrarily large upload into memory before
  the warehouse size check; the cap applies across all files in one request.
  (`tests/test_robustness_audit.py`)
- **Numeric upload validation**: empty/non-finite numeric cells (`""`, `nan`, `inf`) are
  rejected with a clear 422 instead of being coerced to zero or IEEE values; CSV
  coercion keeps non-finite tokens as text for validation to catch.
  (`tests/test_warehouse.py`)
- **Race-free snapshots**: concurrent writers of the same dataset snapshot use unique
  staging directories, so two simultaneous first runs cannot rename each other's
  half-written snapshot. (`tests/test_snapshots.py`)
- **Numeric-ID challenge collisions**: DuckDB and PostgreSQL challenge copies shift
  numeric ids above the dataset's id range (with a per-copy step wider than that range),
  so remapped ids cannot collide with original rows; PostgreSQL now remaps numeric id
  columns as keys rather than scaling them as measures.
  (`tests/test_duckdb_backend.py`)
- **Challenge-probe coincidence retry**: a random challenge copy can land within one
  cent of a non-zero baseline by pure chance (for example a small negative net
  revenue). All three backends (SQLite, DuckDB, PostgreSQL) now retry that ambiguous
  draw with a bounded number of fresh challenge copies instead of falsely rejecting a
  legitimate query; constant queries still fail every draw.
  (`tests/test_challenge_coincidence.py`)
- **Engine-stable receipt artifact hashes**: `sql_artifact_content` rounds SQL-result
  floats to 12 significant digits before hashing, so a receipt produced by DuckDB
  verifies identically under SQLite and across reruns even when parallel aggregation
  changes the last binary digit. Verification still accepts legacy raw digests and
  keeps the tamper check.
  (`tests/test_receipt_float_portability.py`)
- **DuckDB challenge copies now remap keys consistently across joined tables.**
- **Fixed mobile overflow on `/runs`.**
- **Corrected README links and coverage figures.** Coverage is measured across the
  current test suite; historical claims have been updated to reflect the actual count.

### Fixed

- **External truth semantics, sealing and surface consistency**: `external_truth`
  field on receipts now correctly seals and surfaces; fix rebase regression that
  merged duplicate `__post_init__` validations and fixed imports.
- **Question semantics guards - mixed scope**: Refuse mixed or ambiguous metric scopes
  before execution. Previously, asking for revenue for all customers and AOV for
  enterprise customers could apply the enterprise filter to both metrics and issue
  two verified receipts. Use one shared scope after the metric list or ask separately
  for each scope.
- **Question semantics guards - Unicode digits**: Normalize Unicode decimal digits after
  NFKC so mixed-script periods retain their year. Refuse customer-cohort wording even
  across punctuation and invisible separators instead of applying a status to individual
  orders.
- **Question semantics guards - cohort punctuation**: Guard Unicode digits, cohort
  punctuation and aggregation denominators. Previously ambiguous population scopes
  could lead to incorrect metric application.
- **Question semantics guards - one-sided dates**: Support one-sided ISO dates: inclusive
  `from`/`since`/`until` and exclusive `before`/`after`. Previously, only bounded ranges
  were supported.
- **Question semantics guards - average/denominator**: Clarify unsupported averages and
  denominators instead of returning a verified total. The built-in average order value
  remains net revenue divided by order count.
- **Question semantics guards - fuzz operators/refunds/metric aliases/mid-market**:
  Refuse unsupported operators, refund-existence and item predicates, separated
  customer-cohort clauses, conflicting population scopes, incomplete periods and
  subscription metrics on order data before issuing receipts. Recognize Unicode dash
  and whitespace variants of mid-market and small-business, qualified counts such as
  `how many completed orders`, and inclusive ISO ranges written `from … until …`.
- **Question semantics guards - repeat-period/population scope**: Refuse repeated metric
  and ambiguous population scopes before certification and replay. Support repeat
  periods and clarified population scope for metric computation.
- **Snapshot integrity gate**: Refuse duplicate known IDs and orphan references before
  execution, including direct runs and resumed work. Record constraints and diagnostics
  in run events and recheck the dataset on replay without changing the receipt format.
  Enforce known keys and parent references before snapshot execution and receipt replay.
- **Model evidence coverage**: 25 top-level online runs: 23 completed + 2 escalated
  (receiptless); 9 offline-policy top-level and 24 child runs excluded from the top-level
  count. All 23/23 completed receipts/bundles `RECEIPT VERIFIED`. Include receiptless
  model escalations in evidence coverage. Four adjudicated disputes resolved on retry with
  the rejected step re-executed. 12-month revenue trend built from 12 separately verified
  monthly receipts.
- **Website redesign/charts**: Redesigned website with updated charts and screenshots.
  New Mermaid diagrams and SVG charts for protocol, evidence, receipt and system
  architecture. Launch film v2 embedded alongside the 80s cut with captions synced with
  `docs/demo/`. Updated product screenshots for current UI and March evidence.
- **README/docs updates**: Updated STATE and PROGRESS after verified workspace/tolerance
  integration. Refreshed verified receipt and test counts. Clarified workspace and
  tolerance behavior. Updated collected test count and ledger after verified evidence
  coverage fix. Fixed QA findings in quickstart, reproduce, fallback and docs index.
  Added sourced competitive landscape. Clarified zero-key paths, model quotas, backend
  trade-offs and live URL fallbacks. Synced test counts and ledger after round-8 fixes.
- **Mermaid diagrams+SVG charts**: Added Mermaid diagram definitions for protocol,
  evidence, receipt and system architecture. Generated SVG charts for coverage,
  local-backends, online-duration and protocol-counts. Updated diagram themes and
  layouts.
- **launch film v2/screenshots**: Added launch film v2 (`crosscheck-launch-v2.mp4`)
  embedded in the landing hero and demo page. Updated launch film count and shipped
  web assets. Recaptured live and static gallery pages with verified URLs and
  viewport-sized benchmarks. Refreshed product screenshots for current UI and March
  evidence. Made the screenshot gallery browsable with verified URLs.
- **API/CLI refs**: Added API and CLI reference docs. Updated `/api/runs/{id}` exposure
  of `comparison`, `series`, `escalation` and `failure`. CLI `crosscheck verify` now
  accepts one receipt or a JSON array with structured `--json` output. CLI `crosscheck
  run` shows period, ranking, parsed comparison, series and assurance in human-readable
  output.
- **community/dev tooling**: Added professional contributing files for judges/contributors.
  Extended developer Make targets and checked Actions dependencies weekly. Updated
  pre-commit hooks, Dependabot, CodeQL and EditorConfig configurations.
- **packaging wheel assets**: Wheel packaging work completed for distribution.
- **round-4..8 independent judge fixes**: Documented round-4 through round-8 guardrails
  and fixes: round-8 fuzz-audit guardrails sync, round-7 guardrails verified pushed
  and live, round-6 semantics fixes sync, round-5 fixes sync, round-4 scores and
  pending evidence coverage fix. Rejected unbound operators, predicates, metrics and
  scopes before certifying answers. Guarded Unicode digits, cohort punctuation and
  aggregation denominators. Fixed mixed metric scopes before publishing compound answers.

## [0.1.0] - 2026-12-22

The first public release: protocol engine, signed receipts, tamper lab, console, CLI, API, SDK, MCP server, metric contracts and operator control totals.

### Added

- **Protocol engine** with an explicit state machine and enforced invariants: no
  acceptance without two artifacts, no acceptance when both methods are the same, no
  published answer from an escalated run.
- **Event-sourced run log**: append-only SQLite, hash-chained events, chain verification,
  state projection and replay-based resume.
- **Four agent roles** - Planner, Analyst, Verifier, Adjudicator - with pydantic output
  schemas, one repair attempt on invalid JSON, and artifact-grounded values.
- **Tool sandbox**: read-only in-memory SQLite with statement allowlist, row cap, time
  limit and truncation flag; independent row-level recompute that quantifies join fan-out.
- **Dispute loop**: adjudication from artifacts, targeted critique, bounded retries, and
  escalation with no answer when unresolved.
- **Model gateway**: any OpenAI-compatible endpoint, plus a deterministic offline policy
  so the demo and tests are reproducible without a key.
- **Receipts**: sealed answer records that re-execute both methods and check artifact
  hashes; `crosscheck verify` fails when the dataset changed.
- **Web console**: live SSE transcript, docket, receipt with verification, replay mode.
- **HTTP API** and **CLI** (`run`, `verify`, `serve`).
- **Docs**: getting started, concepts, architecture, reference, a worked tutorial.
- **Hardening**: per-run budgets and circuit breaker, prompt-injection-aware prompts,
  no filesystem tool, thread-safe stores.
- **Test suite**: protocol invariants, event tamper detection, sandbox escapes, fan-out
  reconciliation, agent repair loop, API and an end-to-end disputed run.

### Changed

- (none listed)

### Fixed

- **Tolerance provenance and verification trust**: `tolerance.provenance` now fails
  closed on missing (non-legacy), non-object or invalid `run.created` tolerance data;
  unsigned resealed receipts can no longer self-authorize a widened tolerance;
  bundle verify commands preserve exact float precision; resume uses persisted
  tolerance and fails closed on corrupt config instead of silently downgrading.
  (`tests/test_tolerance.py`, `src/crosscheck/receipts.py`,
  `src/crosscheck/orchestrator.py`, `src/crosscheck/bundle.py`)
- **Quickstart install commands**: `docs/JUDGE_PACK.md` and `docs/REPRODUCE.md` now
  install `.[dev,signing]` like the README, so signed-receipt tests pass on a fresh
  clone.
- **`/demo/` replay page on the backend**: the landing footer's Replay link (and the
  sitemap) now resolve on the live service as well as GitHub Pages, serving
  `web/demo.html` instead of a 404.
- **Console replay actions fixed**: replaying a stored run now sets the console's run
  identity, so Verify, Copy JSON, Download bundle and the new Audit report link all act
  on that run (including automatic verification after `receipt.issued`). The runs page
  adds a direct **Report** link for every completed run.
- **SSE cache hardening**: event streams now send `Cache-Control: no-store` so
  `?token=` EventSource credentials are not stored in shared caches.
- **Bounded upload reads**: `POST /api/datasets` reads multipart files with a strict
  remaining byte budget instead of loading an arbitrarily large upload into memory before
  the warehouse size check; the cap applies across all files in one request.
  (`tests/test_robustness_audit.py`)
- **Numeric upload validation**: empty/non-finite numeric cells (`""`, `nan`, `inf`) are
  rejected with a clear 422 instead of being coerced to zero or IEEE values; CSV
  coercion keeps non-finite tokens as text for validation to catch.
  (`tests/test_warehouse.py`)
- **Race-free snapshots**: concurrent writers of the same dataset snapshot use unique
  staging directories, so two simultaneous first runs cannot rename each other's
  half-written snapshot. (`tests/test_snapshots.py`)
- **Numeric-ID challenge collisions**: DuckDB and PostgreSQL challenge copies shift
  numeric ids above the dataset's id range (with a per-copy step wider than that range),
  so remapped ids cannot collide with original rows; PostgreSQL now remaps numeric id
  columns as keys rather than scaling them as measures.
  (`tests/test_duckdb_backend.py`)
- **Challenge-probe coincidence retry**: a random challenge copy can land within one
  cent of a non-zero baseline by pure chance (for example a small negative net
  revenue). All three backends (SQLite, DuckDB, PostgreSQL) now retry that ambiguous
  draw with a bounded number of fresh challenge copies instead of falsely rejecting a
  legitimate query; constant queries still fail every draw.
  (`tests/test_challenge_coincidence.py`)
- **Engine-stable receipt artifact hashes**: `sql_artifact_content` rounds SQL-result
  floats to 12 significant digits before hashing, so a receipt produced by DuckDB
  verifies identically under SQLite and across reruns even when parallel aggregation
  changes the last binary digit. Verification still accepts legacy raw digests and
  keeps the tamper check.
  (`tests/test_receipt_float_portability.py`)
- DuckDB challenge copies now remap keys consistently across joined tables.
- Fixed mobile overflow on `/runs`.
- Corrected README links and coverage figures (94% coverage measured across 785 tests
  at that commit; the suite has since grown to 970 tests at 93% line coverage).
