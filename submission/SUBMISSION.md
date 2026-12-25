# Devpost submission draft

> **Do not submit yet.** This is the package for review. The final publish click is the
> reviewer's. Fill in the `[TO CONFIRM]` placeholders once the repo and video are published.

## Title

**Crosscheck - proof-carrying answers from a multi-agent protocol**

## Subtitle / elevator pitch

Ask your data a question. Get an answer with a receipt. If the agents disagree, the
disagreement is adjudicated before you ever see a number.

## One-line identity

**Crosscheck is a verification protocol for AI analytics: a number is shown only when a
second agent re-derives it a different way, and every answer ships with a receipt anyone
can re-run.**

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
- **Measured scale envelope:** on 50,000 orders / 188,656 rows, one full disputed run
  takes **13.68 s / 438 MB** on the default in-memory SQLite path
  (`scripts/scale.py`; `scripts/duckdb_bench.py` measures 13.97 s / 520 MB); opting into
  `CROSSCHECK_DUCKDB` pushes SQL, randomized challenge copies and the independent
  recompute for built-in metrics into DuckDB, cutting that to **2.18 s / 304 MB**
  (`docs/SCALE.md`, `docs/DUCKDB.md`). DuckDB pushdown is now **automatic by
  default** whenever the optional `duckdb` dependency is installed (it is in
  `.[dev]`; `--sqlite` or `CROSSCHECK_AUTO_DUCKDB=0` opts out), and
  `crosscheck benchmark --orders N` reproduces the per-backend comparison with
  receipt verification in separate processes. **Live PostgreSQL pushdown**
  (`CROSSCHECK_POSTGRES_DSN`,
  `docs/POSTGRES.md`) executes the SQL method, randomized challenge copies and
  built-in independent recompute inside PostgreSQL with challenge-schema cleanup
  and read-only transactions: 50k orders -> **17.47 s / 264 MB** (vs 18.40 s /
  478 MB default SQLite; DuckDB 2.18 s / 304 MB). Four live-database integration
  tests run in the suite. No Snowflake/BigQuery connector; on a minimal install
  without the optional DuckDB/Postgres extras the path is in-memory SQLite -
  stated honestly in `README.md`.
- Source independence is operator-configurable: `CROSSCHECK_ORACLE_DATASET` requires
  acceptance and `verify_receipt` to agree with an independently extracted
  CSV/SQLite ledger dataset (`oracle_sha256` sealed in the receipt), with
  `CROSSCHECK_REQUIRE_ORACLE=1` to make that external check mandatory, and
  `CROSSCHECK_RECONCILIATION` lets a dataset owner supply externally certified
  GL/ledger totals that veto acceptance and fail receipt verification on mismatch;
  no external oracle is shipped with the demo (`SECURITY.md`).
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

- A **planner** decomposes the question into a checkable sub-question. A run verifies one
  claim (it ends in `ACCEPTED`); a multi-part plan runs each part as its own verified run,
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
- It runs on four warehouse metrics (net revenue, order count, average order value, refund
  rate - a join-fanout-sensitive ratio) and a second pack for SaaS MRR from a subscription history, over the shipped seed datasets; grouped/ranked decompositions, dataset-relative periods, and verified quarter-over-quarter comparisons emit sealed `ranking.computed` / `comparison.computed` events (comparison only when every part is accepted)
  (warehouse or SaaS), an uploaded warehouse CSV dataset, or an existing SQLite database.

In the demo, the first query joins refunds before aggregating, so refunds duplicate item
rows. The two methods land $18,069.05 apart; the adjudicator reads the row counts, points
at the join, and the retry lands exactly on the independent total.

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
- **Tool sandbox** (`src/crosscheck/tools/`): one read-only in-memory SQLite per run, statement allowlist,
  `PRAGMA query_only`, row/time limits, plus the independent row-level recompute.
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

Python 3.11+, FastAPI, uvicorn, Pydantic v2, SQLite, vanilla ES modules + CSS, Docker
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

- A working protocol with 696 tests at 93% line coverage, including tamper detection,
  sandbox escapes, the LLM path end to end, MCP framing, the SDK against a real server,
  crash-resume, static mobile/accessibility checks, and full disputed runs on five built-in metrics
  across two dataset packs.
- Measured performance on a 4-vCPU box: a full disputed run is a median of about
  10 ms, and eight concurrent runs finish in roughly 0.1-0.4 s (docs/BENCHMARK.md,
  regenerated by scripts/bench.py; numbers vary with load). These measure the offline
  policy, not a model-backed run. An
  HTTP load test of the running service (20 runs x 3 rounds at concurrency 5) completed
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
  dataset can be a CSV directory, a CSV file or an existing SQLite database, read
  in place and read-only.

## What we learned

Verification is an architecture problem, not a prompt. Once the acceptance rule lives in a
protocol with artifacts, you can reason about an agent's output the way you reason about a
compiler's output - and the model becomes a swappable part instead of the source of truth.

## What's next

More tool pairs beyond SQL + recompute (HTTP vs fixtures, code vs differential tests),
database connectors, multi-user runs, and a trained adjudicator adapter using exported
dispute data.

## Disclosures

All third-party components are credited in the repository's `THIRD_PARTY_NOTICES.md`:
three SIL-OFL-1.1 fonts, the Python dependencies (FastAPI, uvicorn, Pydantic, httpx,
python-multipart; pytest, pytest-cov, ruff, mypy for development), and synthetic demo data generated by
the project itself. No third-party source code was copied into the application.

## Built with

`python` `fastapi` `pydantic` `sqlite` `javascript` `css` `docker` `github-actions` `mcp`

## Links

- **Repository:** [TO CONFIRM - push first] `git bundle` is ready at
  `/data/workspace/crosscheck.bundle`
- **Live demo:** https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console
  (runs while the review sandbox is up; `docker compose up --build` is the durable path)
- **Video (main cut, 73.5s):** [TO CONFIRM - upload `docs/demo/crosscheck-demo.mp4` to YouTube/Vimeo]
- **Video (60s cut):** `docs/demo/crosscheck-demo-60s.mp4` (64.5s)
- **Technical walkthrough (2:07):** `docs/demo/crosscheck-walkthrough.mp4`
- **What the videos show:** the deterministic offline policy, not a hosted LLM -
  there is no model key in the recording environment, and the videos never pretend
  otherwise (see `docs/demo/NOTES.md`).
- **Captions / transcripts:** `docs/demo/crosscheck-demo.srt`, `docs/demo/crosscheck-demo-60s.srt`, `docs/demo/crosscheck-walkthrough.srt`, `docs/demo/TRANSCRIPT-demo.md`, `docs/demo/TRANSCRIPT-demo-60s.md`
- **Architecture write-up:** `docs/ARCHITECTURE.md`
- **Business case (unvalidated, one page):** `submission/BUSINESS_CASE.md`
- **Setup:** `README.md` (60-second quick start)

## Required Devpost fields

| Field | Value |
| --- | --- |
| Project name | Crosscheck |
| Tagline | Proof-carrying answers from a multi-agent protocol |
| Built with | python, fastapi, pydantic, sqlite, javascript, css, docker, github-actions, mcp |
| "Try it out" link | https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console |
| GitHub repo | [TO CONFIRM] |
| Video URL | [TO CONFIRM] |
| Gallery images | `docs/screenshots/landing.png`, `docs/screenshots/console-dispute.png`, `docs/screenshots/console-accepted.png`, `docs/screenshots/receipt.png` |

## Pushing the repo (when a GitHub token is available)

```bash
# from the project root
git bundle create /data/workspace/crosscheck.bundle --all
gh repo create crosscheck --public --source=. --remote=origin --push
# or, without gh:
#   git remote add origin https://github.com/<owner>/crosscheck.git
#   git push -u origin master
```

Never commit the token. The repository has no secrets (`.env` is gitignored).
