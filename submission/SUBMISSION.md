# Devpost submission draft

> **Ready for the human reviewer; never auto-submitted.** The repository and GitHub Pages
> site are published. User-only actions remain before the final Devpost click:
> (1) upload the **2:07 technical walkthrough** (`docs/demo/crosscheck-walkthrough.mp4`,
> 126.9 s, inside the event's 2-4 minute target) to YouTube or Vimeo as Public/Unlisted
> and paste that URL into the Video URL field; the 80.0 s live hero cut can be uploaded
> as a supplemental video. The hub's resources page requires YouTube/Vimeo, not a
> self-hosted MP4.
> (2) **Eligibility check:** the live overview currently states "Students only" and
> "Companies/professional organizations excluded from participation"; the rules page
> is silent and forum questions have no reply. Confirm the submitter/team's eligibility
> with the organizer (`zyrelyx@gmail.com`) before submitting.

## Title

**Crosscheck - the verification layer your analytics agent calls**

## Subtitle / elevator pitch

A number is published only after a second agent re-derives it a different way - and every
answer ships with a receipt anyone can re-run. In a live run of a free model
(`cheaperinference/beam-contributor`, `model_mode: online`), Crosscheck verified
**$97,653.58** from 131 raw rows, accepted on the first attempt; in the offline-policy
walkthrough the same protocol catches a join fan-out that misses by $18,069.05. Try to
[forge the receipt yourself](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_31960e12fefa).

## One-line identity

**Crosscheck is the verification layer for AI analytics: a number is published only when
a second agent re-derives it a different way, and every answer ships with a receipt
anyone can re-run - including the wrong attempt it caught.**

## Who pays

An analytics or finance team preparing a board-level or audited report that must defend a
number. The analyst is on the hook for the number; the data or analytics lead buys the
verification layer behind the analytics agent they already use (API, SDK, MCP). Pricing
is per verified answer - the consumption meter finance teams already accept - with the
open-source core free.

## Result so far

- On 400 plan-built runs (100 datasets x 4 metrics) the first method was wrong every
  time, the protocol caught every dispute, and **0 wrong answers were accepted**
  (false-accept rate 0.0%) - `scripts/evaluate.py`, `docs/EVALUATION.md`.
- On 60 runs with 20 heterogeneous wrong opening queries (constants, wrong periods,
  segments, measures, aggregates, fan-out joins, empty results) the protocol accepted
  **0 wrong answers** - 47 recovered (40 after a dispute), 7 escalated, 6 rejected at
  the tool gate, 0 failed. Recovery is critique-driven within the offline policy, not
  general model-driven SQL repair (`scripts/adversarial_eval.py`, `docs/EVALUATION.md`).
- A test suite and a mutation catalogue over the protocol, the receipt verifier, the
  resume path and the parser (`scripts/mutate.py`, run sharded in CI).
- **Measured scale envelope:** `crosscheck benchmark --orders 50000` ran each backend
  in a separate process and verified both receipts for the same answer. See
  `docs/DUCKDB.md` for the paired results and earlier `scripts/duckdb_bench.py`
  measurements. `docs/SCALE.md` reports the separate SQLite scaling study from
  `scripts/scale.py`. DuckDB is a core dependency and pushdown is automatic.
  `CROSSCHECK_DUCKDB` selects an existing warehouse; `--sqlite` or
  `CROSSCHECK_AUTO_DUCKDB=0` opts out of automatic pushdown. The optional `postgres`
  extra and `CROSSCHECK_POSTGRES_DSN` enable live PostgreSQL (`docs/POSTGRES.md`).
  No Snowflake or BigQuery connector ships.
- Source independence is operator-configurable: `CROSSCHECK_ORACLE_DATASET` requires
  acceptance and `verify_receipt` to agree with an independently extracted
  CSV/SQLite ledger dataset (`oracle_sha256` sealed in the receipt), with
  `CROSSCHECK_REQUIRE_ORACLE=1` to make that external check mandatory, and
  `CROSSCHECK_RECONCILIATION` (or runtime `POST /api/reconciliation/totals` / the
  console's control-total form) lets a dataset owner supply operator-supplied
  GL/ledger totals that veto acceptance and fail receipt verification on mismatch.
  No real external oracle is shipped; a labelled synthetic control total in
  `config/reconciliation.example.json` powers the second live scene where both methods
  agree and publication is still blocked (`docs/SCENARIOS.md`, `SECURITY.md`).
- A live **tamper lab** ([open it](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify)): load a real sealed receipt, edit the answer or a
  re-executed step, recompute the seal, and watch re-execution reject the forgery with
  the failing check names (stateless `POST /api/verify`; no stored run consulted).
- A **second scene** where both methods agree on Q3 completed midmarket revenue ($93,097.63) and a
  labelled synthetic ledger control total ($91,500.00) still blocks publication - no
  receipt, escalation reason shown. Scene commands/expected outputs: `docs/SCENARIOS.md`.
- Live datasets: the warehouse demo, a SaaS MRR pack, and a custom-schema `tickets-demo`
  (`open_tickets`, `support_hours` from JSON contracts) all verify on the deployment.
- A live deployment and three narrated videos (the links are at the end).

## Inspiration

AI assistants are fluent and unauditable. A number arrives with total confidence and no
evidence - and in data work it goes straight into a board deck. Multi-agent systems make
it worse: more agents produce more confident wrong answers, and "the agents agreed" means
nothing when they share the same blind spot. Devpost's 2026 developer data puts reasoning
errors (40%) and unpredictable outputs (32%) among the top three blockers for teams
building with AI. We wanted a system where a model can be wrong without the system being
wrong.

## Why now

Teams deploying AI into regulated work are being asked to show their reasoning. The EU AI
Act's Article 12, for example, requires high-risk AI systems to allow automatic event
logging - plus, for biometric systems under Annex III 1(a), the reference database behind
an output and the humans involved in verification.
Crosscheck is not a certified system and makes no compliance claim - but the receipt it
produces (methods, artifacts, dataset identity, the ruling) is the shape of that record,
built at the protocol level rather than bolted on afterwards.

## What it does

Crosscheck is a multi-agent runtime for answers that can be checked.

- A **planner** decomposes the question into checkable parts. Each run checks one
  claim; a multi-part plan runs each part separately,
  in order, never truncating to the first.
- An **analyst** writes read-only SQL, runs it in a sandbox, and claims the result. The
  claim is tied to the artifact - if the stated number does not match what the query
  returned, the protocol corrects it.
- A **verifier** must re-derive the number by a *different* method: raw rows grouped per
  order in plain Python, no joins. The protocol rejects a verifier that repeats the
  analyst's method.
- If the two agree, the answer is accepted. If not, the verdict is **DISPUTED** and an
  **adjudicator** rules on the artifacts - naming the culprit and issuing a targeted
  critique.
- The analyst retries with that critique, or the run **escalates to a human with no
  published answer**.
- Every accepted answer ships with a **receipt** (a content hash - tamper-evident, not a signature) that re-executes both methods and
  checks artifact hashes - including the rejected attempt - and carries the ruling that
  explains it, so the receipt proves the correction. Point it at different data and it fails loudly.
- Five built-in metrics span two packs: warehouse (net revenue, order count, average
  order value and refund rate) and SaaS (MRR from subscription history).
- Group by segment, region or status, or rank segments or regions highest to lowest
  or vice versa (`ranking.computed`). Relative periods use the dataset's latest date.
  A period or entity comparison emits `comparison.computed` only after both parts
  are accepted. A monthly trend in a named year emits `series.computed` only after
  all 12 monthly parts are accepted.

In the offline-policy fan-out scene (also shown in the technical walkthrough and the
sample receipt), the first query joins refunds before aggregating, so refunds duplicate
item rows. The two methods land $18,069.05 apart; the adjudicator reads the row counts,
points at the join, and the retry lands exactly on the independent total. The live-model
hero film instead shows the actual live run: the free model's plan and SQL, the protocol
correcting its stated claim to the artifact, independent recomputation to $97,653.58,
accepted on attempt one.

## How we built it

- **Protocol engine** (`src/crosscheck/protocol.py`): an explicit state machine with invariants - no
  acceptance without two artifacts, no acceptance when both methods are the same, no
  answer from an escalated run.
- **Event-sourced state** (`src/crosscheck/events.py`): every step is appended to a hash-chained SQLite
  log; run state, claims and the receipt are projections, which makes replay, tamper
  detection and resume possible.
- **Agent layer** (`src/crosscheck/agents/`): four roles with pydantic output contracts, one repair
  attempt on invalid JSON, and values always taken from artifacts.
- **Extension point** (`src/crosscheck/metrics.py`): a metric is one `MetricDefinition` - SQL for both
  passes plus the independent method - and `register_metric` wires it into the planner,
  the analyst, the verifier and the receipt verifier without editing the package.
- **Tool sandbox** (`src/crosscheck/tools/`): read-only queries, statement allowlist,
  row/time limits and independent row-level recomputation. DuckDB handles SQL and
  randomized challenge copies by default; SQLite also enforces `PRAGMA query_only`.
- **Model boundary** (`src/crosscheck/llm/`): any OpenAI-compatible endpoint; a deterministic offline
  policy when no model endpoint is configured, so the demo is reproducible.
- **Interface**: FastAPI + SSE, a vanilla-ES-module console (the docket, the transcript,
  the receipt), a runs history page and static docs. No build step. The landing page
  replays a real recorded run from static JSON, so the product is visible even with the
  backend down.
- **Operability**: dataset registry with validated uploads, request ids and security
  headers, rate limiting, optional bearer auth, Prometheus/JSON metrics, idempotent run
  creation, paginated history, retention pruning, and a fail-closed model boundary
  (`CROSSCHECK_MODEL_FALLBACK=none` by default; `policy` is an explicit opt-in that
  seals `model_mode=online-fallback`).
- **Integrations**: an MCP server (`ask_data`, `verify_receipt`, `list_datasets`) so other
  agents can call Crosscheck, and a Python SDK.
- **Durability**: the event log is a write-ahead log; `crosscheck resume` continues a
  killed run (tested by crashing one mid-challenge).

## Technologies used

Python 3.11+, FastAPI, uvicorn, Pydantic v2, DuckDB, SQLite, vanilla ES modules + CSS, Docker
Compose, GitHub Actions, ffmpeg/edge-tts for the demo video.

## Challenges

- Making "independent" real: enforcing a different method at the protocol level, not in a
  prompt.
- Keeping the numbers honest: the artifact is authoritative, so neither the analyst's nor
  the verifier's prose can move a value.
- Making a model-free environment still demonstrate the agent architecture honestly
  (see ADR 0004).
- Giving the dispute a *reason*, not just a red banner: the adjudicator's critique is
  derived from the join's row inflation.

## Accomplishments

- A working protocol with 950 tests collected and 93% line coverage with optional Postgres/signing extras and the test database present (plain installs skip optional tests and report ~90%; measured 2026-12-26), including tamper detection,
  sandbox escapes, the model path with a scripted gateway, MCP framing, the SDK against a real server,
  crash-resume, static mobile/accessibility checks, and full disputed runs on five built-in metrics
  across two dataset packs.
- **Fresh-clone release QA (2026-12-26):** a clean clone with its own venv followed
  the README quickstart (install, CLI run/verify text + --json, `verify-all`, oracle
  example, local server, online demo) and `scripts/verify.sh` 6/6 PASS; the live
  landing page, console, runs history and guide pages plus all 15 same-origin
  assets returned 200 with no console errors at 390x844 and 1280x800 (the runs
  history mobile overflow was found and fixed); all three MP4s play
  (earlier cuts: 81.9 s / 61.9 s / 126.9 s, H.264/AAC, captions; the hero cuts
  were re-rendered with a live free-model run on 2026-12-26 at 80.0 s / 66.7 s).
  The live demo database is curated: at final QA **19/19 stored receipts verified on
  the live service, 0 failed, 2 escalated runs correctly have no receipt (21 runs)**;
  the live workspace uses its own isolated database/data dir. Local
  `crosscheck verify-all --dataset data/demo` re-checks the same records with snapshots.
- Offline-policy measurements distinguish the in-process benchmark (docs/BENCHMARK.md,
  excluding dataset generation and HTTP) from the running service. The HTTP load
  test (20 runs x 3 rounds at concurrency 5) completed
  and verified all 60 runs at ~6 runs/s, with a 74 ms median start latency
  (docs/LOADTEST.md).
- A demo where the system catches its own wrong answer and explains why - with every
  number computed from shipped seed data.
- A receipt that a third party can re-run, optionally signed with an operator-held
  key: Ed25519 over the receipt hash when the key is an Ed25519 private key (the
  `signing` extra), HMAC-SHA256 otherwise (symmetric - key possession, not identity;
  stated plainly in `SECURITY.md`).
- A metric contract that checks both methods against an answer computed from the plan
  that built the data - a third source of truth - under segment, date and status
  filters, on MRR ties and orphan rows, on edge cases and through a SQLite source.
- A shadow-mode evaluation on plan-built datasets: 400 runs, the first method wrong in
  every one, every dispute caught and resolved, and **0 accepted wrong answers**
  (95% upper bound 0.75%; `scripts/evaluate.py`, `docs/EVALUATION.md`).
- Mutation testing of the rules that matter: a fault-injection catalogue over the
  protocol, the receipt verifier, the resume path, the metric registry, the SQLite
  source, dataset path containment, receipt signing, intent parsing, the no-data
  guard, the multi-part runners and the auth gate; every killable mutation is killed
  (`scripts/mutate.py`; the current count lives in `README.md`, never here).
- One claim per run, but every part answered: a multi-part plan runs each part as its
  own verified run, from the CLI and the API. A declared metric is one
  `MetricDefinition`, picked up by the planner, both methods and the verifier. A
  dataset can come from CSV or Parquet files, an existing SQLite or DuckDB database,
  or live PostgreSQL. The upload API accepts CSV, Parquet or a mix of both.

## What we learned

Verification is an architecture problem, not a prompt. Once the acceptance rule lives in a
protocol with artifacts, you can reason about an agent's output the way you reason about a
compiler's output - and the model becomes a swappable part instead of the source of truth.

## What's next

More tool pairs beyond SQL + recompute (HTTP vs fixtures, code vs differential tests),
additional database connectors, tenant isolation, and a trained adjudicator adapter using exported
dispute data.

## Disclosures

All third-party components are credited in the repository's `THIRD_PARTY_NOTICES.md`:
three SIL-OFL-1.1 fonts, the Python dependencies (DuckDB, FastAPI, uvicorn, Pydantic, httpx,
python-multipart; pytest, pytest-cov, ruff, mypy for development), and synthetic demo data generated by
the project itself. No third-party source code was copied into the application.

## Built with

`python` `fastapi` `pydantic` `duckdb` `sqlite` `javascript` `css` `docker` `github-actions` `mcp`

## Links

- **Repository:** https://github.com/tejas0111/crosscheck
- **Static site / replay / docs (GitHub Pages):** https://tejas0111.github.io/crosscheck/
- **Live console (temporary review sandbox):** https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console
  (`docker compose up --build` is the durable path)
- **Required video host (PENDING USER):** upload the **technical walkthrough (2:07,
  126.9 s)** to YouTube/Vimeo as Public or Unlisted (fits the event resources page's 2-4 minute
  target) and use that URL in the Devpost Video URL field.
  - Walkthrough mirror pending upload: https://tejas0111.github.io/crosscheck/assets/walkthrough.mp4
  - Supplemental live hero cut (80.0 s, optional second upload):
    https://tejas0111.github.io/crosscheck/assets/demo.mp4
  - Short cut 66.7 s: `docs/demo/crosscheck-demo-60s.mp4`
- **Receipts:** hosted receipts are Ed25519-signed; the public key is
  `config/receipt-public-key.pem`. Editing/re-sealing fails `signature` + the changed
  check; portable sample 25/25, live receipt 17/17, stored-run verify 20/20.
- **What the videos show:** the 80.0 s hero cut and its 66.7 s short cut were captured
  from the running service with a live free model (`cheaperinference/beam-contributor`,
  `model_mode: online`, run `run_31960e12fefa` completed and verified; run
  `run_df2f458bffea` escalated on the labelled ledger control). Both carry a burned-in
  `LIVE FREE MODEL - BEAM-CONTRIBUTOR - MODEL_MODE ONLINE` badge. The 3-minute technical
  walkthrough was recorded earlier under the deterministic offline policy and keeps its
  `OFFLINE POLICY - NO MODEL KEY` badge. Details and limits: `docs/demo/NOTES.md`.
- **Captions / transcripts:** `docs/demo/crosscheck-demo.srt`, `docs/demo/crosscheck-demo-60s.srt`, `docs/demo/crosscheck-walkthrough.srt`, `docs/demo/TRANSCRIPT-demo.md`, `docs/demo/TRANSCRIPT-demo-60s.md`
- **Architecture write-up:** `docs/ARCHITECTURE.md`
- **Business case (unvalidated, one page):** `submission/BUSINESS_CASE.md`
- **Setup:** `README.md` (60-second quick start)

## Required Devpost fields

| Field | Value |
| --- | --- |
| Project name | Crosscheck |
| Tagline | The verification layer your analytics agent calls |
| Built with | python, fastapi, pydantic, duckdb, sqlite, javascript, css, docker, github-actions, mcp |
| "Try it out" link | https://tejas0111.github.io/crosscheck/ |
| GitHub repo | https://github.com/tejas0111/crosscheck |
| Video URL | **PENDING:** YouTube/Vimeo Public/Unlisted URL of the 2:07 walkthrough (2-4 min target); optional supplemental 80 s live cut |
| Eligibility check | **PENDING:** confirm student-only eligibility (overview says students only, companies excluded; rules page silent) |
| Interactive console (temporary) | https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console |
| Gallery images | `docs/screenshots/landing.png`, `docs/screenshots/console-dispute.png`, `docs/screenshots/console-accepted.png`, `docs/screenshots/receipt.png` |

## Published

The repository is public at https://github.com/tejas0111/crosscheck. Push `master`
(or dispatch the Deploy GitHub Pages workflow) to update the static site at
https://tejas0111.github.io/crosscheck/ via `scripts/build_pages.py`. Never commit the
token; the repository has no secrets (`.env` is gitignored).
