# Checkpoint 1 - after ~55 cycles

Written 2026-12-22 as required every 50 cycles. It records where the project stands, with
evidence, so a later cycle can start from facts instead of memory.

## What exists

**Product:** Crosscheck - a multi-agent protocol that only shows a number after a second
agent re-derives it by a different method, adjudicates disagreements, and seals accepted
answers into re-runnable receipts.

| Area | State |
| --- | --- |
| Protocol | explicit state machine with invariants; escalates with no answer when unresolved |
| State | append-only hash-chained event log; projections; replay-based resume |
| Methods | SQL sandbox vs row-level Python; four metrics across two dataset packs (revenue, order count, AOV, SaaS MRR) |
| Agents | four roles, pydantic contracts, one repair, artifact-grounded values, offline policy |
| Model layer | any OpenAI-compatible endpoint; graceful `model.fallback`; no key required |
| API | typed responses and errors, SSE with Last-Event-ID, idempotency keys, pagination, datasets, resume, metrics, security headers, rate limits |
| Integrations | MCP server (3 tools), Python SDK, CLI, examples |
| Operations | Docker + Compose, CI, `scripts/verify.sh`, retention (`prune`), `compact` |

## Evidence at this checkpoint

- Tests: **203+**, line coverage ~90% (`make coverage`); `ruff` and `mypy` clean, scripts
  included.
- Verification gate: `bash scripts/verify.sh` -> ALL CHECKS PASSED (5).
- Clean-room: a fresh clone with a new venv passes the gate from the README alone.
- Load test: all runs verified at ~8 runs/s with a 37 ms median start latency.
- Receipts: `crosscheck verify` re-executes both methods, including the rejected attempt.
- Submission audit: 17/17 references resolve; no broken links in 40+ markdown files or on
  the live site; secret scan clean.

## Open risks

1. **No public repository or uploaded video** - both need the user (`GITHUB_TOKEN`, a video
   host). Until then the submission cannot be filed.
2. **The recorded demo uses the offline policy**, not a hosted model (no key here). The
   model path is implemented and tested.
3. **The independent method is same-author** - structurally different, not independently
   sourced.
4. **The live URL lasts only while the sandbox runs.**
5. Visual 375px checks cannot be captured (Chromium is killed); static tests cover the
   contract.

## Scorecard at the checkpoint

Architecture 9 · Innovation 9 · Utility 9 · Demo 9 (weighted 9.00). Code quality 9,
documentation 9, reproducibility 9.

## What the next 50 cycles should target

- Anything the three independent judges surface that is fixable without credentials.
- Keeping every document consistent with the code (the recurring stale-number problem is
  handled by propagating counts each cycle).
- Not adding surface for its own sake: the remaining gaps are credentials and
  independence, not features.
