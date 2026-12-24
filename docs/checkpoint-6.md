# Checkpoint 6 - after ~250 cycles

Written 2026-12-24 as required every 50 cycles. Checkpoint 5 covered cycles 151-200;
this one covers 201-250.

## What exists

**Product:** Crosscheck - a protocol that only shows a number after a second agent
re-derives it by a different method, adjudicates disagreements, and seals accepted
answers into re-runnable receipts.

| Area | State |
| --- | --- |
| Protocol | typed state machine with enforced invariants; method identity from artifact shape; acceptance requires two artifacts, distinct methods, agreement, and a bound derivation challenge |
| State | hash-chained append-only SQLite WAL event log; chain verified in API/CLI `verify` and on resume; replay/crash-resume guarded by dataset hash; content-addressed snapshots with bounded pruning |
| Methods | read-only in-memory SQLite sandbox with `EXPLAIN` authorizer, allowlist, `query_only`, progress/row caps; independent Python recompute; 20-family adversarial suite; optional read-only DuckDB pushdown backend (`CROSSCHECK_DUCKDB`) |
| Anti-cheat | unmarked collision-free randomized 2-3x challenge copies + secret numeric factor, bound to the independent recomputation on acceptance and receipt verification; static rejection of answer-scale numeric literals, `CASE ... THEN <literal>`, and `IIF` literal branches |
| Receipts | re-execute accepted and rejected steps + rulings; bind question/metric/filters, versioned business definition, `model_mode` (with `online-fallback` provenance), event chain, optional HMAC/Ed25519 signature; owner-approved definition pinning (`CROSSCHECK_APPROVED_DEFINITIONS`) |
| Question surface | closed-vocabulary refusal-first parser; exact month-year and ISO `from/to` ranges; grouped-by-segment and by-month decomposition; two JSON-declared metric contract paths |
| Operations | FastAPI/SSE, CLI with persisted event log, MCP server, Python SDK, bounded worker/SSE pools, proxy-aware bounded rate limiter, CSP/auth/Prometheus, Docker, CI with sharded mutation matrix, `verify.sh`, `scripts/audit_submission.py` |
| Evidence | 400-run shadow evaluation (0 false accepts, 95% upper bound 0.75%); 20-family / 60-run adversarial suite (0 false accepts, 0 autonomous repairs, 48 escalated, 12 tool-rejected); evaluated on ~69 independent three-judge panels |

## Evidence at this checkpoint

- Tests: **508**, line coverage **94%**; ruff and mypy clean.
- Mutation catalogue: **111** entries, **102** killable, all killed; 9 documented equivalents. `scripts/mutate.py --check` → 111/111 apply and compile. Sharded CI runs; a sponsor shard confirmed 19/19 killable killed.
- Gate: `bash scripts/verify.sh` → ALL CHECKS PASSED (5). Fresh bundle clone passes 5/5 and the README CLI example (`RECEIPT VERIFIED` with `--db`).
- Scale (measured, honest): 50,000 orders / 188,656 rows → **6,520 ms and 369 MB** peak per disputed run (SQLite path); DuckDB pushdown 1,783 ms / 432 MB. Derivation probes cost ~3x time and ~2.2x memory.
- Live deployment: `https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech` (ephemeral sandbox; Docker Compose is the durable path). 25/25 receipt checks pass; grouped part receipts verify.
- Panel history: ~69 panels across 250 cycles, weighted range ~6.0-7.85, recent average ~7.0, rank top 2-10%.

## Major fixes in cycles 201-250 (all reproduced before fixing)

- Silent misparses that published wrong certified numbers: `"monthly revenue"` (annual total), `"from 2026-07-01 to 2026-09-30"` (+187% overstatement), temporal verbs; fixed with explicit granularity refusals and ISO-range precedence.
- Soundness bypasses: `instr(order_id,'~')` marker fingerprint, count-fingerprint literal branch, `IIF`/`CAST` literal branch, `97653 + 0.58` integer+decimal answer construction; fixed with unmarked collision-free challenge copies, bound independent-recompute checks, and static literal guards (with false positives on string literals, numeric thresholds, and `LIMIT` removed).
- Integrity gaps: `verify` and `resume` did not verify the event hash chain; CLI `run` used in-memory stores; API verify skipped snapshot fallback; resume did not check dataset hash; all fixed.
- Durability: immutable content-addressed dataset snapshots with bounded pruning (fixing disk exhaustion), full-fail-closed default for `CROSSCHECK_MODEL_FALLBACK=none`, proxy-aware bounded rate limiter, SSE stream cap, replay after `ACCEPTED`.
- Coverage/UX: by-month decomposition, exact month-year periods, self-contained grouped part questions, `sell`/`sold`/`placed`/`generate` vocabulary, multi-part API/console visibility, corrected receipt screenshot, release handoff checklist, adversarial eval classifier matching published docs.

## What this still cannot do (unchanged, mostly user-gated)

- **No real-model run.** The model path is implemented and tested only with a scripted gateway; no hosted LLM has been evaluated or recorded. Requires a user-supplied `CROSSCHECK_MODEL_BASE_URL` / `CROSSCHECK_MODEL_API_KEY` / `CROSSCHECK_MODEL`.
- **No published domain deliverables.** No `GITHUB_TOKEN` (public repo), no video hosting/upload, and the final Devpost submit click is never performed by the assistant. Source is a local bundle at `/data/workspace/crosscheck.bundle`; videos and submission draft are local.
- **Shared-author semantics.** Both methods and the evaluation truth encode the same author's business definitions (`revenue:booked-all-statuses-v1`); a shared wrong definition passes both. Partially mitigated by versioned definition sealing, approval pinning, and explicit disclosure.
- **Prototype-scale data plane.** Whole-dataset Python + in-memory SQLite copies, 2 default workers, single-user; no Postgres/Snowflake connector or streaming Python recompute.
- **No autonomous recovery on arbitrary wrong SQL.** 0/60 adversarial openings were repaired; the protocol fails safe by escalating.

## Next

Continue the loop until a STOP file exists or the Dec 31 2026 deadline passes. Next
checkpoint (7) at cycle 300.
