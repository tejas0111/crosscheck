# Checkpoint 9 - cycles 351-400

**Date:** 2026-12-26. **Deadline:** Dec 31, 2026, 7:15 am PST / 10:15 am EST.
**Repo:** `/data/workspace/zyrelyx-hackathon`. **STOP:** none; the loop continues.
**Path:** local git + `/data/workspace/crosscheck.bundle` (public push is user-only).

## Where the product stands

- **Identity:** "Crosscheck - the verification layer your analytics agent calls."
  A number is published only after a second agent re-derives it by a different method;
  every answer ships with a receipt anyone can re-run, including the wrong attempt it
  caught.
- **Hero demo:** board-deck Q3 enterprise revenue is $115,722.63 from a naive fan-out
  join vs $97,653.58 from independent per-order recompute - the adjudicator names the
  join, the retry lands on $97,653.58, and the receipt re-executes both methods.
- **Three ten-second proofs** (`docs/SCENARIOS.md`):
  1. **Catch the fan-out** - methods disagree; nothing published until the retry
     verifies.
  2. **Both methods agree, the ledger says no** - both compute $93,097.63 for Q3
     completed midmarket revenue; `config/reconciliation.example.json` supplies a
     labelled synthetic control total of $91,500.00; the run escalates with **no
     receipt**. Generic rankings and the enterprise demo are unaffected.
  3. **Tamper lab `/verify`** - loads a real sealed receipt (22/22 checks). Edit the
     answer (+$1), step or question; recompute the seal via `POST /api/receipts/seal`
     (public checksum), then `POST /api/verify`; a re-sealed forgery fails re-execution
     (`21/22`; `seal` passes, `answer` fails `97,654.58 vs evidence 97,653.58`).
     Reset restores 22/22. Raw JSON text is preserved so float spellings keep the
     original seal.
- **Positioning update:** hero, title, README, SUBMISSION, BUSINESS_CASE, JUDGE_PACK,
  FAQ, DIFFERENTIATION and research docs moved from "multi-agent protocol" to the
  concrete board-deck number and the verification-layer wedge, with a "Who pays"
  section (analytics/finance team preparing a board-level or audited report; per
  verified answer).
- **Film:** hero cut **81.9 s** (`docs/demo/crosscheck-demo.mp4`) includes hook,
  dispute/ruling/retry, receipt, ledger-blocked console scene and `/verify` tamper
  rejection; short cut **61.9 s**; walkthrough **126.9 s**; captions, soft subtitle
  tracks, transcripts and `web/assets/demo.mp4` refreshed.

## Major fixes shipped in cycles 351-400

- **Parser refuses what it cannot represent:** more than one region/status/segment/
  quarter/year/month/date; explicit ISO single date (start=end) and range validation;
  numeric thresholds/currency/comparators and leftover numeric identifiers; `through
  <date>`; relative years (`last/previous year`) combine with Q3 or month and mixed
  relative+explicit periods refuse; `previous year` subtraction fixed.
- **No-data / zero semantics:** empty periods no longer certify `0` orders / `0.00%`
  refund rate / all-zero rankings; `_zero_population_exists` checks recompute population
  evidence for built-ins, MRR and custom metrics; legitimate Feb 2026 enterprise zero
  refund rate still verifies.
- **Grouping safety:** `_grouped_plan` refuses grouping and filtering the same
  dimension, refuses SaaS MRR status grouping, requires the chosen table to carry the
  grouping column, refuses empty domains and includes every present value (no invented
  warehouse statuses on custom/SaaS schemas).
- **API warehouse correctness:** auto DuckDB is resolved per dataset (`Settings.
  auto_duckdb`, `Orchestrator._settings_for`, per-dataset `_verify_checks`); fixed live
  demo-saas "subscriptions table does not exist" and activated `tickets-demo` metrics.
- **Receipt verification:** relative-period receipts ("last quarter") now bind their
  question with the dataset reference date; relative receipt tests assert all checks
  pass.
- **UI / usability:** multi-part answer labels and ranking summary ordering; console
  polls delayed ranking parts; comparison confidence includes `+`; mobile grid tracks
  `minmax(0,1fr)`/`min-width:0`; closed upload row hidden; ranking/comparison/series
  headlines in `#r-answer`; raw float preservation in the verifier; runs table links
  to `/verify?run=<id>`.

## Evidence

- **Tests:** **921 collected**, all passing; **93% line coverage** (5,897 statements,
  387 missed) measured 2026-12-26 with the optional Postgres + signing extras and local
  PostgreSQL test DB present (a clone skipping optional tests measures ~90%).
- **Gates:** `scripts/verify.sh` 6/6 (lint, mypy, pytest, protocol run, independent
  oracle fixture, MCP); `scripts/mutate.py --check` 133/133 apply and compile;
  `scripts/audit_submission.py` 35/35 references resolve + 5 publication placeholders
  PENDING.
- **Live deployment:** `https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech`,
  DuckDB backend, offline-policy model, 3 seed datasets; env
  `CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json` and
  `CROSSCHECK_RECONCILIATION=config/reconciliation.example.json`; curated run history.
- **Live QA:** `/verify` 22/22 → tampered/re-sealed → 21/22 (`answer` fails, seal
  passes) → reset 22/22; 390px routes have `docW == bodyW == viewport`; scene one
  completes $97,653.58 and verifies; scene two escalates with reason `(91,500.00)`;
  SaaS MRR returns $44,004.82 and verifies; tickets returns 4 tickets and verifies;
  compare/ranking replay headlines verified; videos 1920x1080 h264/aac/mov_text with
  the offline-policy badge.

## Judge panel history (weighted means)

- Round 111 8.19; 112 8.55; 113 7.32; 114 7.39; 115 7.25; 116 7.57; 117 7.20;
  118 7.10; 119 7.20; 120 6.87; 121 6.71; **122 7.48** after repositioning
  (iceman 7.25, beam 7.25, astra 7.95); **123 7.18** (iceman 6.65, beam 7.65,
  astra 7.25) after finding union/mixed-period semantic false accepts and the
  unscoped-total disclosure, all fixed.
- The post-112 dip reflects tougher adversarial judges finding real verified-wrong
  answers (multi-region drop, single-day year drop, thresholds/ids, SaaS invented
  statuses, empty-period zeros, relative-year wrong period, API cross-dataset DuckDB).
  Each was fixed with tests; the remaining score caps are structural/user-only
  (offline policy, same-author method, narrow 2-pack scope, unpublished links).

## Real competitor field (2026-12-26)

- Devpost gallery Cloudflare-blocked; GitHub search for the exact event phrase found
  207 repositories (not a submission count). Detailed notes in
  `docs/research/zyrelyx-rivals-2026.md` and `zyrelyx-rivals-deep.md`.
- Direct rivals: **AegisMesh** (same orders/items/refunds fan-out scenario),
  **Counterfoil** (month-end reconciliation, recorded local 4B model evaluation),
  **Ledgerline**, **LedgerGuard**, **Breakwater**; same-rubric projects ProofRelay,
  ProofGrid, TraceForge, VeriFlow, RelayMesh; simple verticals Fine Print, QC Lab
  Copilot, TwinOps. Multi-agent orchestration entries dominate the field.
- Why simple/rough wins: Agentware 2026 Copyhold #1 (narrow, simulated, constrained
  authority/read-back) vs CI Coroner #15 (polished, usefulness 3/5, "what advantage
  does AI give?"); OpenAI Build Week winners constrain models with deterministic
  cores; DataHub Blackbox/Hindsight evidence gates; Attest Fleet cautionary post-mortem
  (person, concrete caught result, finished links, live uncut task).

## Remaining weaknesses / blockers

- **User-only:** public repository push / `GITHUB_TOKEN`; hosted video URL upload;
  real model API key (`CROSSCHECK_MODEL_*`); durable host beyond the review sandbox;
  final Devpost review + submit (never clicked; 5 `[TO CONFIRM]` placeholders).
- **Structural:** offline policy drives the recorded/demo runs; independent method is
  same-author (mitigated by labelled ledger control in scene two plus optional external
  oracle/reconciliation, not cured); two built-in packs plus declared JSON metrics; no
  Snowflake/BigQuery; single shared workspace; synthetic ledger fixture is not a real
  GL; no customers/pilots/revenue.
- **Port after round 122:** fixed console docket run ID, verifier clears stale
  evidence while rechecking, corrected scenario wording, specific exclusion
  refusal, and moved the synthetic ledger control to the completed-midmarket
  slice so generic rankings still verify. 921 tests after those fixes; 93% coverage (5,897 statements, 387 missed).
- **Next after checkpoint 9:** final coverage/verify, freeze code; user publishes
  repo + video + submits.
