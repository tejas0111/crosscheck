# Checkpoint 8 - after 350 cycles

Written 2026-12-26, covering cycles 301-350. Checkpoint 7 covered cycles 251-300.

## What changed in cycles 301-350

The product moved from a strong verification protocol with optional data-plane
extras to a default-columnar, multi-shape, auditable release with a verified clean
install and mobile-clean web surface.

### Data plane and packaging
- **DuckDB pushdown is automatic by default and DuckDB is a core dependency**
  (`pyproject.toml`). The CLI/API materialize the dataset into a hash-keyed
  read-only DuckDB file (`var/duckdb/<dataset_sha256>.duckdb`); `--sqlite` or
  `CROSSCHECK_AUTO_DUCKDB=0` opts out; `CROSSCHECK_DUCKDB` points at an existing
  warehouse. Benchmark CLI (`crosscheck benchmark --orders N`) runs each backend
  in its own subprocess with peak RSS and receipt verification
  (`docs/benchmark-latest.json`: 50k orders -> SQLite 31.1 s / 457 MB vs DuckDB
  3.1 s / 338 MB, identical answer `7,012,448.57`, both verified).
- **Fixed a real DuckDB challenge-copy bug:** ID salts were per-table, breaking
  join-consistent entity keys during perturbation probes; one shared remap now
  matches SQLite/PostgreSQL (`tests/test_duckdb_backend.py`).
- **Parquet support:** `--dataset` accepts a `.parquet`/`.pq` file or directory
  of Parquet tables; `POST /api/datasets` accepts Parquet and mixed
  CSV/Parquet uploads (bounded decode, duplicate-table detection, 201 response
  includes computed supported metrics). The Parquet demo export has the exact
  canonical dataset SHA-256.
- **SQLite robustness:** `temp_store=MEMORY` on event/run stores, SQLite
  sandbox, dataset loader and compaction; `busy_timeout=15000`; concurrent
  append test uses `spawn`. A full root disk no longer breaks paginated
  `list_runs` or 50k-row analytic queries.
- **PostgreSQL pushdown** remains optional (`CROSSCHECK_POSTGRES_DSN`), with
  live integration tests.

### Question surface
- **Fifth built-in metric `refund_rate`** (join-fanout ratio): demo Q3 enterprise
  naive 5.55% vs verified **3.72%** ($3,772.42 / $101,426.00), computed in SQL,
  Python recompute, DuckDB recompute, and the adjudicator's own third path.
- **Verified comparisons:**
  - period-over-period (`How much did net revenue change from Q2 to Q3 ...?`)
    -> two verified part receipts then sealed `comparison.computed` (labels,
    values, delta, pct_change, part receipt hashes); no partial comparison.
  - entity comparisons (`Compare net revenue for enterprise and smb in Q3`,
    `between`, `vs`): enterprise $97,653.58 -> smb $88,172.10 (-$9,481.48,
    -9.71%).
- **Verified monthly trend series** (`monthly trend ... in 2026`, `by month`,
  `month by month`): 12 independently verified monthly receipts; sealed
  `series.computed` only when all 12 accepted (Jan $30,357.75 -> Dec
  $23,662.89, -22.05%); refused for missing year / point-in-time MRR.
- **Natural phrasing without loosening semantics:** contractions (`What's`,
  curly apostrophe), non-semantic fillers (`tell me`, `during`, `place`,
  `bring in`, passive `earned by`) normalize safely; `median`, forecasts,
  future tense (`what'll`), percentages, arbitrary groupings and thresholds
  remain refused.
- **Declarative metric contracts:** `ratio`/`difference` derived ops (nested up
  to depth 2, shared filters, child joins, validation, zero-denominator
  errors); contracts sharing table requirements coalesce into one pack; grouped
  and ranking decompositions work on custom packs. Shipped runnable third-party
  schema demo `data/tickets-demo` + `config/metrics.example.json`: verified
  4 open tickets (Q3 enterprise), 8.50 support hours (SMB), grouped 4/3/2,
  ranking top enterprise 4.0.
- **Copy-paste declared-metric verification:** `crosscheck verify` loads
  `CROSSCHECK_METRIC_CONTRACTS`; `load_contracts` is idempotent for identical
  definitions and rejects conflicting redefinitions.

### Interfaces, governance, UX
- **MCP `ask_data` supports multi-part questions** (grouped/ranking, months,
  comparisons): returns per-part answers/receipts/verdicts/rulings plus
  top-level `ranking`/`comparison`; incomplete comparisons withhold the lone
  answer (`ESCALATED`).
- **CLI:** human output shows resolved ISO period, verified ranking, comparison
  and series summaries, assurance/model mode, and backend; `verify` accepts a
  single receipt or a JSON array and emits structured `--json`;
  `verify-all` re-verifies every stored receipt against snapshots and event
  chains; `benchmark` measures backends.
- **API/console:** `GET /api/runs/{id}` exposes `comparison`, `series`,
  `escalation`, `failure`; console renders verified comparisons, monthly series
  (12 points with receipts), escalation reasons, example chips; mobile `/runs`
  overflow fixed (`position: relative` on scroll wrapper); stateless
  `POST /api/verify` for single/batch receipts (no run DB required); `/api/whoami`.
- **RBAC and scoping:** `CROSSCHECK_TOKENS="label:role:token[@dataset1|dataset2]"`:
  `admin` / `analyst` / `reader` with constant-time token matching, optional
  per-dataset access scopes enforced across dataset listing, run CRUD/streams,
  stateless verify and whoami; scoped tokens cannot create/delete global
  datasets; authenticated runs record their `actor` in `run.created`. Honest
  scope: shared storage access control, not separate tenant databases.
- **Online model path:** Verifier may propose a read-only second derivation;
  it runs under the same sandbox, is sealed as `model_derivation` and
  re-executed by `verify_receipt` (`model.derivation-reexecuted`). Scripted
  loopback online demonstration (`scripts/online_demo.py`,
  `docs/ONLINE_DEMO.md`) exercises the real HTTP gateway end to end and is
  clearly labelled as a simulation.
- **Docs/QA:** `docs/brief.md` with official sources; README/FAQ/submission/
  JUDGE_PACK audited against measured facts; `CHANGELOG.md` refreshed; release
  checklist commands corrected; `SECURITY.md` links fixed; fresh-clone release
  QA passed quickstart, verify.sh 6/6, live routes/assets 200, mobile 390x844
  and desktop 1280x800 with no console errors, videos play with captions.

## Evidence at checkpoint 8
- **833 tests**, **94% line coverage** (measured 2026-12-26: 5,697 statements,
  362 missed (re-measured at 833 tests); gateway 98%); `ruff` and `mypy` clean (mypy ignores uninstalled
  optional extras via overrides).
- `scripts/verify.sh` **6/6 PASS** including from a clean fresh clone with its
  own venv; `mypy` optional-extras clean; postgres-extra test skips cleanly in
  dev-only install.
- Mutation catalogue: **133** entries, **123** killable, all killed; 10
  documented equivalent; `scripts/mutate.py --check` 133/133.
- `scripts/audit_submission.py`: **33/33 references resolve**, 5 explicit
  `TO CONFIRM` publication placeholders remain.
- Live demo DB curated: `crosscheck verify-all --db crosscheck.db` ->
  **verified 21/21 stored receipts**, 1 refused run skipped; live `/api/health`
  200 with `warehouse_backend: duckdb`.
- Panels in cycles 301-350 (~6 panels): weighted means ranged ~7.3-8.5 with
  individual judge scores from 5.9 (harsh skeptic) to 9.25 (sponsor); recurring
  top scores cite protocol invariants, receipts, mutation/shadow evaluation and
  demo clarity; persistent objections remain user-gated or structural.

## Remaining weaknesses (honest)
1. **No real hosted-model run or key.** Model path is integration-tested over
   real HTTP against scripted fixtures only. User must supply
   `CROSSCHECK_MODEL_BASE_URL`, `CROSSCHECK_MODEL_API_KEY`,
   `CROSSCHECK_MODEL` (e.g. `subq-savant-1.4-free`).
2. **No published public artifacts.** No `GITHUB_TOKEN`/public remote (local
   bundle `/data/workspace/crosscheck.bundle`); videos are local only (no hosted
   URL); live URL expires with the sandbox; `submission/SUBMISSION.md` says
   "Do not submit yet" with 5 placeholders; final Devpost submit is never
   clicked by the assistant.
3. **Same-author semantics.** SQL and independent recompute are written by the
   same author; external oracle/GL reconciliation/approved definitions are
   operator-supplied, not shipped as certified external truth. The tickets
   demo oracle fixture is explicitly plumbing, not a GL.
4. **Scope limits:** five built-in metrics, two packs, SQLite/DuckDB/Postgres
   only (no Snowflake/BigQuery), shared workspace storage with access scopes
   rather than physical tenant isolation, one 4-vCPU box for load numbers.
5. **Offline policy still the default demo**; online autonomous repair on
   arbitrary bad SQL remains unproven without a real model key.

## Next
Continue the loop until a STOP file exists or the Dec 31 2026 deadline passes;
next checkpoint at cycle 400 if the loop continues. User-only publishing steps
(repo push, hosted video, optional real-model run, final Devpost submit) remain
the decisive gap to winning.
