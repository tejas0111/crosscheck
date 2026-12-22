# Checkpoint 2 - after ~75 cycles

Written 2026-12-22 as required every 50 cycles. It records where the project stands,
with evidence, so a later cycle can start from facts instead of memory.
Checkpoint 1 covered the first ~55 entries in `docs/PROGRESS.md`; this one covers
cycles 50-74, most of which were driven by independent judge panels.

## What exists

**Product:** Crosscheck - a multi-agent protocol that only shows a number after a
second agent re-derives it by a different method, adjudicates disagreements, and seals
accepted answers into re-runnable receipts.

| Area | State |
| --- | --- |
| Protocol | explicit state machine; methods derived from artifact kinds; acceptance needs both artifacts, different methods, agreeing values |
| State | append-only hash-chained event log; projections; replay-based resume that keeps the rejected attempt in the receipt |
| Methods | SQL sandbox vs row-level Python; four metrics across two packs (revenue, order count, AOV, SaaS MRR); declared metrics through a registry |
| Receipts | re-execute both accepted methods and the rejected attempt; require both methods, agreement, a genuinely disagreeing rejected step and matching rulings |
| Sources | CSV directory, single CSV, or a SQLite database (read-only) |
| Agents | four roles, pydantic contracts, one repair, artifact-grounded values, offline policy; model rulings grounded against artifacts |
| Model layer | any OpenAI-compatible endpoint; graceful `model.fallback`; no key required |
| API | typed responses and errors, SSE, idempotency, pagination, datasets, resume, metrics; bearer token on every `/api` route when configured (health public) |
| Integrations | MCP server, Python SDK, CLI, examples |
| Operations | Docker + Compose, CI on `main`/`master`, `scripts/verify.sh`, `scripts/mutate.py`, prune, compact |

## Evidence at this checkpoint

- Tests: **273**, line coverage **93%**; `ruff` and `mypy` clean, scripts included.
- Verification gate: `bash scripts/verify.sh` -> ALL CHECKS PASSED (5) when the disk
  allows mypy to write its cache. `/data` is 100% full in this sandbox; with
  `--cache-dir=/dev/null` mypy passes, so a failed mypy step under disk exhaustion is
  not a type error.
- Mutation check: `scripts/mutate.py` injects 28 faults into the protocol, receipt
  verifier, resume path, metric registry, SQLite source and auth gate; **27/27
  killable mutations killed**, the 28th equivalent.
- Metric contract: `tests/test_metric_contract.py` checks both methods against an
  answer computed from the plan that built the data (a third source of truth), under
  filters, on MRR ties and orphan rows, on edge cases, and through a SQLite source.
  It found two real shared-semantics gaps (refunds on item-less orders; an untested
  sibling seed).
- Receipts: a forged, resealed receipt missing the independent method is rejected.
- Live deployment: public console and `/api/health` return 200; a real run completes
  and its receipt verifies.
- Submission audit: 17/17 references resolve; the bundle at
  `/data/workspace/crosscheck.bundle` verifies at HEAD.

## What changed since checkpoint 1 (cycles 50-74)

- **Independent panels replaced self-assessment.** Five panels of three fresh judges
  have scored the entry from the submission and the official criteria alone. The
  self-assessed 9.00 is retired; the working number is the panel's.
- **The panels' concrete findings were fixed**, each with a test: forged receipts,
  a retry that ignored the ruling, ungrounded model rulings, stale method labels,
  resume losing the correction, certified misparses ("last quarter", "mid-market"),
  an empty period certified as $0.00, a hardcoded "Net revenue" correction, an empty
  SQL result in resumed adjudication, read routes left open, and a submission that
  disagreed with the repository in seven places.
- **Assurance tools were added:** a metric contract with a construction oracle, and
  mutation testing - both aimed at the objection that agreement between two
  same-author implementations proves consistency, not truth.

## Open risks

1. **No public repository or uploaded video**, and nothing filed on Devpost - both
   need the user (`GITHUB_TOKEN`, a video host, the submit click). Until then the entry
   is unrankable as submitted.
2. **No real-model run is demonstrated.** There is no API key in this environment; the
   model path is implemented and tested against a scripted gateway only. The demo, the
   live deployment and the benchmarks run the documented offline policy.
3. **The independent method is same-author.** It is structurally different (SQL engine
   vs a Python row walk) and now checked against a constructed oracle, but not
   independently sourced.
4. **The live URL lasts only while the sandbox runs.**
5. **The walkthrough video is stale** (it says 109 tests). Re-rendering is blocked by a
   100%-full disk, and re-recording would not change the structural objections.
6. **Disk is at 100%**, which intermittently breaks tool output and caches; caches are
   cleaned as needed and `opencode.db` must never be deleted.
7. **Eligibility ambiguity:** a forum post said "students only" while the rules do not.
   Assumed open; confirm with the organizer.

## Scorecard at the checkpoint

Independent panels, weighted: round 1 **6.70-7.25** (top 5%), round 3
**6.85-7.10**, round 4 **6.10-6.70**, round 5 **6.10-7.10** (top 10-15%). Scores move
with the judges, not monotonically; the honest current working number is the latest
panel, and it is not a win. The structural gaps - real-model demo, independence,
public links - are the ones all panels keep naming.

## What the next 50 cycles should target

- Anything a panel names that can be fixed locally, tests first.
- If credentials appear: publish the repo, upload the video, record a real-model run,
  then file the submission.
- Keep mutation and contract coverage extending with each new code path (auth, SQLite,
  resume, no-data handling).
- Keep every document consistent with the code; counts are propagated each cycle.
- Do not add surface for its own sake: the remaining gaps are credentials, a model
  key, and independence - not features.
