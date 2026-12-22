# Checkpoint 3 - after ~100 cycles

Written 2026-12-22 as required every 50 cycles. It records where the project stands,
with evidence, so a later cycle can start from facts instead of memory.
Checkpoint 2 covered cycles 50-74; this one covers 75-100.

## What exists

**Product:** Crosscheck - a multi-agent protocol that only shows a number after a
second agent re-derives it by a different method, adjudicates disagreements, and seals
accepted answers into re-runnable receipts.

| Area | State |
| --- | --- |
| Protocol | explicit state machine; methods derived from artifact kinds; acceptance needs both artifacts, different methods, agreeing values |
| State | append-only hash-chained event log; projections; replay-based resume that keeps the rejected attempt; CLI `verify-chain` |
| Methods | SQL sandbox vs row-level Python; four built-in metrics; declared metrics through a registry; a metric contract checked against a construction-known oracle |
| Receipts | re-execute both accepted methods and the rejected attempt; require both methods, agreement, a genuinely disagreeing rejected step and matching rulings; optional HMAC signature over the hash |
| Sources | CSV directory, single CSV, or a SQLite database (read-only) |
| Plans | one claim per run; a multi-part plan runs each part as its own run, sequentially, from the CLI and the API (`{run_id}-p1` ...) |
| Agents | four roles, pydantic contracts, one repair, artifact-grounded values, offline policy; the adjudicator re-derives both numbers itself; a model ruling is grounded against them |
| Model layer | any OpenAI-compatible endpoint; graceful `model.fallback`; no key required; failure paths (invalid JSON, hallucinated table, timeout) tested |
| API | typed responses and errors, SSE woken on append, idempotency, pagination, datasets, async resume (202), metrics; bearer token on every `/api` route when configured (health public) |
| Integrations | MCP server, Python SDK, CLI, examples |
| Operations | Docker + Compose, CI on `main`/`master`, `scripts/verify.sh`, `scripts/mutate.py`, prune, compact |

## Evidence at this checkpoint

- Tests: **308**, line coverage **93%**; `ruff` and `mypy` clean.
- Mutation check: **50/50 killable mutations killed** (51 total, one equivalent),
  spanning the protocol, receipts, resume, registry, SQLite source, path containment,
  signing, auth, intent parsing, no-data guard and multi-part runners.
- Verification gate: `bash scripts/verify.sh` -> ALL CHECKS PASSED (5) when the disk
  allows mypy to write its cache. `/data` is 100% full; with
  `--cache-dir=/dev/null` mypy passes, so a failed mypy step under disk exhaustion is
  not a type error.
- Metric contract: both methods are checked against the answer computed from the plan
  that built the data - under filters (segment, dates, status, combined), on MRR ties
  and orphan rows, on edge cases, and through a SQLite source.
- Receipts: a forged receipt missing the independent method is rejected; a tampered,
  resealed receipt fails its signature when one is present.
- Live deployment: public console and `/api/health` return 200; a real run completes
  and its receipt verifies.
- Submission audit: 17/17 references resolve; the bundle verifies at HEAD.

## What changed since checkpoint 2 (cycles 75-100)

- **The judges' concrete findings, fixed with tests:** a destructive path traversal in
  the dataset API; prompts describing the warehouse schema to a SaaS dataset; an
  ungrounded adjudicator; a resume that lost the correction; certified misparses
  ("last quarter", "mid-market"); an empty period certified as $0.00; a hardcoded
  "Net revenue" correction; a forged receipt that verified; read routes left open;
  a synchronous resume; SSE polling; a compound question silently answered in part;
  a fabricated "99,999 rows" card and contradictory benchmark numbers.
- **The multi-part runner:** one claim per run, but a plan's parts now each run as
  their own verified run, from the CLI and the API.
- **The metric registry:** a metric is one declaration; adding one no longer means
  editing the planner, analyst, recompute, formatting and verifier separately.
- **Signed receipts:** optional HMAC over the receipt hash, with an honest statement
  that it is symmetric.
- **A SQLite source:** an existing database can be read in place, read-only.

## Open risks

1. **No public repository or uploaded video**, and nothing filed on Devpost - both
   need the user (`GITHUB_TOKEN`, a video host, the submit click).
2. **No real-model run is demonstrated.** No API key exists in this environment; the
   model path is implemented and tested against a scripted gateway, including its
   failure modes. The demo, live deployment and benchmarks run the offline policy.
3. **The independent method is same-author.** Mitigated by a construction-known
   oracle, a status filter, mutation testing and a third-source contract - not
   eliminated.
4. **The live URL lasts only while the sandbox runs.**
5. **Disk is at 100%**, which intermittently breaks caches and tool output; caches are
   cleaned as needed and `opencode.db` must never be deleted.
6. **Eligibility ambiguity:** a forum post said "students only" while the rules do not.
   Assumed open; confirm with the organizer.

## Scorecard at the checkpoint

Independent panels (weighted): round 5 **6.10-7.10**, round 6 **6.10-7.30**, round 7
**6.10-7.10**, round 8 **6.85-7.10**, round 9 **7.00-7.10** - top 5-15% throughout.
Scores move with the judges, not monotonically. The recurring objections are the
real-model demo, same-author independence, and unpublished repo/video.

## What the next 50 cycles should target

- Anything a panel names that can be fixed locally, tests first.
- If credentials or a model key appear: publish, record a real-model run, file.
- Keep mutation and contract coverage extending with each new code path.
- Keep every document consistent with the code; counts are propagated each cycle.
- Do not add surface for its own sake: the remaining gaps are credentials, a model
  key, and independence - not features.
