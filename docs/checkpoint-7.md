# Checkpoint 7 - after 300 cycles

Written 2026-12-25, covering cycles 251-300. Checkpoint 6 covered cycles 201-250.

## What changed in cycles 251-300

Strategy shifted at cycle 266 from incremental guardrail repair to substantive
data-plane and governance upgrades, after ~10 panels plateaued with the same
three objections (no live warehouse, same-snapshot verification, narrow utility).

### Data plane
- **Live PostgreSQL pushdown backend** (`src/crosscheck/postgres_backend.py`,
  `CROSSCHECK_POSTGRES_DSN`): SQL method, randomized 2-3x derivation challenge
  copies (indexed, `ANALYZE`d `UNLOGGED` tables in `_cc_challenge`, dropped in
  `finally`), and built-in independent recompute all execute in PostgreSQL. User
  SQL runs in `BEGIN READ ONLY` with `statement_timeout`. One streamed snapshot
  binds receipt identity. Four live-DB integration tests; `postgres` extra,
  `docs/POSTGRES.md`, `scripts/postgres_load.py`, `scripts/postgres_bench.py`.
  **Measured 50,000 orders / 188,656 rows: 17.47 s / 264 MB vs default SQLite
  18.40 s / 478 MB** (and DuckDB 2.18 s / 304 MB).
- **Streaming DuckDB independent recompute** (`duckdb_recompute.py`): SQL
  aggregation on active challenge tables removes per-probe Python snapshots;
  **2,175 ms / 304 MB** at 50k orders (was 2,997 ms / 543 MB).
- **Arbitrary CSV schemas via declared contracts**: `independent.join_key`
  enables two-table row walks; upload validation accepts custom schemas when a
  registered contract supports them; CI provisions a `postgres:17` service and
  three test databases.

### Source independence and governance
- `CROSSCHECK_RECONCILIATION` (externally certified GL totals),
  `CROSSCHECK_ORACLE_DATASET` (independent CSV/SQLite extract), and
  `CROSSCHECK_ORACLE_PG_DSN` (separate PostgreSQL database via `oracle_db.py`):
  acceptance requires agreement, receipts seal `oracle_sha256` and
  `assurance` (`same-snapshot` vs `independent-source`), and `verify_receipt`
  enforces `oracle.present`/`oracle.source-agrees`.
  `CROSSCHECK_REQUIRE_ORACLE=1` makes an oracle mandatory at acceptance **and**
  verification. `scripts/verify.sh` runs a clearly labelled demo-oracle fixture
  (not an external GL).
- `CROSSCHECK_READ_TOKEN` scoped read-only API role; `CROSSCHECK_ACTOR` seals
  operator identity in the hash-chained `run.created` event. `/api/health` and
  `/api/runs/{id}` expose backend, oracle, assurance and model-mode posture;
  CLI `verify` and the console render them too.

### Question surface and UX
- Relative periods (`last quarter`, `this month`, `last year`) resolve from the
  **dataset's latest date**, never wall-clock time, and seal exact ISO ranges.
- Receipt-backed rankings by `segment`, `region`, and `status` via multi-part
  decomposition + hash-chained `ranking.computed` event, surfaced in API, CLI,
  and console.
- Mobile console horizontal overflow found by 390x844 Chromium screenshot and
  fixed; all four mobile pages and all three demo MP4s verified.
- WAL append retry hardened for 5-process contention; signal-safe `mutate.py`
  restore; startup reconciliation of orphaned runs; receipt-referenced snapshot
  protection; real HTTP OpenAI-compatible integration test; branch-scoped CASE/IIF
  literal guard (string-literal CAST and scientific-notation bypasses closed,
  `BETWEEN`/`IN`/`LIMIT`/`DECIMAL(10,2)` false positives removed); multi-table
  contract grounding for adjudicator; two independent derivation probes.

## Evidence at checkpoint 7
- **582 tests**, 94% line coverage; ruff and mypy clean.
- `scripts/verify.sh` **6/6 PASS** (lint, types, pytest, protocol run,
  independent oracle demo fixture, MCP smoke).
- Mutation catalogue: **133** entries, **123** killable, all killed; 10
  documented equivalents; `scripts/mutate.py --check` 133/133.
- `scripts/audit_submission.py` **32/32 references resolve**, plus explicit
  `PENDING 5 publication placeholder(s)` report.
- Live URL `https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/health`
  200; PostgreSQL 17 benchmark and oracle databases online on this sandbox.
- Panel history: ~100 independent three-judge panels; default-model panels
  ~6.5-7.5 weighted, `iceman-contributor-free` panels ~5.2-6.7 weighted;
  rank top ~5-30% depending on judge model and whether verification scripts
  complete under shared-box CPU contention.

## Remaining weaknesses (honest)
1. **No real hosted-model run or evaluation.** Model path is implemented and
   integration-tested over real HTTP against a local fixture server, but no
   API key is available. Requires user-supplied `CROSSCHECK_MODEL_BASE_URL`,
   `CROSSCHECK_MODEL_API_KEY`, `CROSSCHECK_MODEL=subq-savant-1.4-free`.
2. **No public deliverables.** No `GITHUB_TOKEN` / public git remote; only
   `/data/workspace/crosscheck.bundle`. Three captioned MP4s are local; no video
   hosting. Live URL expires with this sandbox. Submission draft
   `submission/SUBMISSION.md` says "Do not submit yet" with 5 `[TO CONFIRM]`
   placeholders. Final Devpost submit click is never performed by the assistant.
3. **Shared-author semantics remain** unless an operator supplies an external
   oracle or certified GL totals; no external ledger ships with the demo.
4. **Postgres/DuckDB memory is reduced but not zero**: one streamed baseline
   snapshot is read for receipt identity/artifact hashes; no Snowflake/BigQuery
   connector, no multi-tenant storage isolation beyond the read-only role.
5. **Offline policy is still the showcased demo**, so autonomous model-driven
   self-repair on arbitrary wrong SQL (0/60 adversarial autonomous repairs) is
   unproven.

## Next
Continue the loop until a STOP file exists or the Dec 31 2026 deadline passes;
checkpoint 8 at cycle 350. User-only publishing/credentials remain the decisive
gap to winning.
