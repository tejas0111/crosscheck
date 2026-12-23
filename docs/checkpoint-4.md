# Checkpoint 4 - after ~160 cycles

Written 2026-12-23 as required every 50 cycles. It records where the project stands,
with evidence, so a later cycle can start from facts instead of memory.
Checkpoint 3 covered cycles 75-100; this one covers 101-150 and the work since.

## What exists

**Product:** Crosscheck - a multi-agent protocol that only shows a number after a
second agent re-derives it by a different method, adjudicates disagreements, and seals
accepted answers into re-runnable receipts.

| Area | State |
| --- | --- |
| Protocol | explicit state machine; methods derived from artifact kinds; acceptance needs both artifacts, different methods, agreeing values (within one cent, float-safe) |
| State | append-only hash-chained event log; projections; replay-based resume that keeps the rejected attempt; CLI and API chain checks; append retries on a cross-process sequence collision |
| Methods | SQL sandbox vs row-level Python; four built-in metrics; declared metrics through a registry; a metric contract checked against a construction-known oracle, filters (segment, dates, status, region), MRR ties/orphans, edge cases, SQLite and DuckDB sources, and a DuckDB cross-engine check |
| Receipts | re-execute both accepted methods and the rejected attempt; require both methods, agreement, a genuinely disagreeing rejected step and matching rulings; optional HMAC or Ed25519 signature over the hash |
| Sources | CSV directory, single CSV, SQLite database, DuckDB database - all read-only, all keeping the same dataset identity |
| Plans | one claim per run; a multi-part plan runs each part as its own run (CLI and API); "by segment" expands to one part per segment; compound metric questions split into parts |
| Agents | four roles, pydantic contracts, one repair, artifact-grounded values, offline policy; the adjudicator computes its own naive and row-level numbers; a model ruling is grounded against them; retries follow the ruling's culprit |
| Model layer | any OpenAI-compatible endpoint; graceful `model.fallback`; no key required; failure paths (invalid JSON, hallucinated table, timeout) tested; prompts carry the live schema |
| API | typed responses and errors, SSE woken on append, idempotency, pagination, datasets, async resume (202), metrics, `chain_valid`; bearer token on every `/api` route when configured (health public); dataset changes from a remote client require a token |
| Integrations | MCP server, Python SDK, CLI, examples |
| Operations | Docker + Compose, CI on `main`/`master`, `scripts/verify.sh`, `scripts/mutate.py` (with locking and crash recovery), `scripts/scale.py`, prune, compact |

## Evidence at this checkpoint

- Tests: **394**, line coverage **93%**; `ruff` and `mypy` clean.
- Mutation check: **73/73 killable mutations killed** (74 total, one equivalent),
  spanning the protocol, receipts, resume, registry, sources, path containment,
  signing, auth, intent parsing, no-data guard and multi-part runners.
- Verification gate: `bash scripts/verify.sh` -> ALL CHECKS PASSED (5) when the disk
  allows mypy to write its cache. `/data` is 100% full; with
  `--cache-dir=/dev/null` mypy passes.
- Scale: `docs/SCALE.md` measures 50,000 orders / 188,656 rows -> ~2.1 s and 164 MB
  peak per disputed run.
- Receipts: a forged receipt missing the independent method is rejected; a tampered,
  resealed receipt fails its signature when one is present.
- Live deployment: public console and `/api/health` return 200; real runs complete and
  their receipts verify.
- Submission audit: 21/21 references resolve; the bundle verifies at HEAD.

## What changed since checkpoint 3 (cycles 101-150)

- **Many concrete panel findings fixed, each with a test:** constant SQL accepted as a
  method; path traversal in the dataset API; the analyst prompt describing the
  warehouse to a SaaS dataset; dropped qualifiers (months, regions, two segments,
  gross/profit, unknown filter words); empty periods certified as $0.00; the
  adjudicator sharing the verifier's code; region missing from the adjudicator; a
  resume retry that lost its evidence; the stale landing replay; contradictory
  benchmark numbers; a fabricated "99,999 rows" card; the walkthrough's stale count.
- **Multi-part execution** reached the API and the CLI, with "by segment" expansion.
- **The metric registry** and **optional Ed25519 signing** landed.
- **SQLite and DuckDB sources** joined the CSV inputs.
- **SSE streams** wake on append instead of polling, and **resume** runs in the worker
  pool (202).
- **An independent code review** found a mutation harness that counted syntax errors
  as kills; the harness now compiles each mutation, and the rotted entries were
  repaired and re-verified.

## Open risks

1. **No public repository or uploaded video**, and nothing filed on Devpost - both
   need the user (`GITHUB_TOKEN`, a video host, the submit click).
2. **No real-model run is demonstrated.** No API key exists here; the model path is
   tested against a scripted gateway, including its failure modes. Every demo, video
   and benchmark runs the offline policy.
3. **The independent method is same-author.** Mitigated by a construction-known
   oracle, a second SQL engine, a cross-engine test and mutation testing - not
   eliminated. The README says so and lists what this cannot catch.
4. **The live URL lasts only while the sandbox runs** (it has gone down and been
   restarted several times).
5. **Disk is at 100%**, which intermittently breaks caches and tool output; caches
   are cleaned as needed and `opencode.db` must never be deleted.
6. **Eligibility ambiguity:** a forum post said "students only" while the rules do
   not. Assumed open; confirm with the organizer.

## Scorecard at the checkpoint

Independent panels (weighted): round 5 6.10-7.10, round 6 6.10-7.30, round 7
6.10-7.10, round 8 6.85-7.10, round 9 7.00-7.10, rounds 10-25 between 6.0 and 7.7.
Rank: top 3-15% throughout, mostly top 10%. The recurring objections are the
real-model demo, same-author independence, and unpublished repo/video.

## What the next 50 cycles should target

- Anything a panel names that can be fixed locally, tests first.
- If credentials or a model key appear: publish, record a real-model run, file.
- Keep the contract, mutation catalogue and docs consistent with each new code path.
- Do not add surface for its own sake: the remaining gaps are credentials, a model
  key, and independence - not features.
