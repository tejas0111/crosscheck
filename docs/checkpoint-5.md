# Checkpoint 5 - after ~200 cycles

Written 2026-12-23 as required every 50 cycles. Checkpoint 4 covered cycles 101-150;
this one covers 151-200.

## What exists

**Product:** Crosscheck - a multi-agent protocol that only shows a number after a
second agent re-derives it by a different method, adjudicates disagreements, and seals
accepted answers into re-runnable receipts.

| Area | State |
| --- | --- |
| Protocol | explicit state machine; methods from artifact kinds; acceptance needs both artifacts, different methods, values within one cent (float-safe) |
| State | hash-chained event log; replay resume; chain checks in the CLI and the API; cross-process append retry |
| Methods | SQL sandbox vs row-level Python; four built-in metrics; declared metrics via a registry; the adjudicator computes both its naive and row-level numbers itself |
| Evidence | a metric contract against a construction-known oracle; a 400-run shadow evaluation with 0 accepted wrong answers (95% upper bound 0.75%); 15 adversarial openings, 0 accepted wrong; DuckDB cross-engine checks |
| Receipts | re-execute accepted and rejected methods; require both methods, agreement, a disagreeing rejected step and rulings; optional HMAC or Ed25519 signature |
| Sources | CSV directory, CSV file, SQLite database, DuckDB database - all read-only, same identity |
| Plans | one claim per run; multi-part plans run each part as its own run (CLI and API); "by segment" expands; parts are labelled |
| Agents | four roles, typed contracts, one repair, artifact-grounded values, offline policy; model SQL errors are repaired once with the database's message |
| API | typed responses, SSE woken on append, idempotent creation, async resume (202), chain validity, auth on every route when configured, remote dataset changes refused without a token |
| Operations | Docker, CI with a mutation matrix, `verify.sh`, `mutate.py --check` + sharded runs, `scale.py`, `bench.py`, `loadtest.py`, prune, compact |

## Evidence at this checkpoint

- Tests: **414**, line coverage **94%**; `ruff` and `mypy` clean.
- Mutation catalogue: 74 entries, 73 killable, each verified killed (a full run
  completed at an earlier count; the newest entries were verified individually - the
  sandbox restarts frequently).
- `scripts/mutate.py --check`: 74/74 entries apply and compile.
- The gate: `bash scripts/verify.sh` -> ALL CHECKS PASSED (5) when the disk allows
  mypy's cache; `/data` is full, so `--cache-dir=/dev/null` is used when needed.
- Scale: 50,000 orders / 188,656 rows -> ~2.1 s and 164 MB peak per disputed run.
- A fresh clone of the bundle passes all tests and runs the README example.
- Submission audit: 26/26 references resolve.

## What changed since checkpoint 4 (cycles 151-200)

- **Panel-driven fixes:** misleading zero for empty periods, a unit filter the verifier
  dropped, the adjudicator not applying region, a resumed retry losing its ruling,
  the landing replay not verifying, an entity id dropped from a question, "gross"
  answered as net, months and seasons dropped, two segments or quarters silently
  reduced to the first, unknown filter words dropped.
- **New capability:** grouped-by-segment questions, part labelling, region filters,
  SaaS-shaped uploads, DuckDB sources, Ed25519 signing, an evaluation harness with
  adversarial cases and a cross-engine check, `--check` and sharding for the mutation
  harness, and CI enforcement of the catalogue.
- **Documentation:** three independent audits (submission claims, docs against code,
  code review) with all findings fixed; checkpoint 4; a differentiation read; a
  business case; four research records.

## Open risks

1. **No public repository or uploaded video**, and nothing filed on Devpost - both
   need the user (`GITHUB_TOKEN` is not set in this environment, `gh` is not
   authenticated).
2. **No real-model run is demonstrated.** No API key exists here; the model path is
   tested against a scripted gateway, including failure and repair, but no real model
   has driven it.
3. **The independent method is same-author**, mitigated by the oracle, a second SQL
   engine, DuckDB cross-checks and mutation testing - not eliminated.
4. **The live URL lasts only while the sandbox runs** (it has gone down and been
   restarted many times).
5. **Disk is at 100%**, which intermittently breaks caches and tool output.
6. **Eligibility ambiguity:** a forum post said "students only" while the rules do not.

## Scorecard at the checkpoint

Panels across the project: weighted 6.0-7.7, rank top 3-15%, mostly top 10%. Recent
rounds: 7.10/6.95/7.25 (round 33). The recurring objections are the real-model demo,
same-author independence, and unpublished repo/video.

## What the next 50 cycles should target

- The user-only blockers first: publish, host the video, record a real-model run, file.
- Otherwise only fixes with a test and a verifiable claim; panels every few cycles,
  since each round still tends to find one concrete bug.
- Keep counts propagated and the catalogue valid (`mutate.py --check`).
