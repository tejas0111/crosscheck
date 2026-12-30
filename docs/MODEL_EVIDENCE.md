# Real-model evidence

Captured 2026-12-29T20:11:22Z from the live instance <https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech> by `scripts/model_evidence.py` (GET-only).

- Service reports `model: online`, `model_name: cheaperinference/beam-contributor`, backend `duckdb`.
- Every row below is a stored run on the live service whose receipt carries `model_mode: online` (43 runs) or the labelled `online-fallback` (1 run, where a model reply was repaired by the deterministic policy); the model planned the question, wrote the SQL and stated its answer. Protocol checks, not the model, decide publication.
- `receipts re-verified locally` means the run's downloadable bundle was extracted on this machine and `crosscheck verify receipt.json --dataset data` returned `RECEIPT VERIFIED` against the sealed CSV snapshot (`CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json` when the bundle carries a contract, as its README.txt says).

## Coverage: 44 receipts, not 44 independent requests

**44/44 is a replay result, not an online success rate.** The [capture](model-evidence.json)
contains 23 top-level run IDs and 21 `-pN` children. One monthly trend alone accounts
for 12 receipts. The [collector](../scripts/model_evidence.py) selects `online` and
`online-fallback` run details before counting outcomes. The [API](../src/crosscheck/api/app.py)
returns blank `model_mode` without a receipt, so the captured zero escalations cannot
measure refusals. Failed detail fetches are also skipped.

**Separate GET-only check, 2026-12-30.** `/api/runs?limit=100` returned 58 stored
records: 56 completed, two escalated, none marked failed. Twelve were configured for
`offline-policy`. The other 46 were configured for `cheaperinference/beam-contributor`:
all 44 IDs above plus `run_df2f458bffea` and `run_88abc47cda50`. Excluding child IDs
leaves **25 model-configured top-level runs: 23 completed, two escalated**. Both
escalations had no receipt, blank mode and a control-total mismatch; each run's
`/api/runs/{id}/events.json` recorded four `model.called` events. These calls are
outside the 176 below. This is a snapshot of retained runs, not a count of all requests
submitted or a benchmark of accuracy. The original capture alone cannot establish
that denominator. Regenerating the table with the script does not reproduce this
separate check.

## Summary (selected receipts only)

| Measure | Value |
| --- | ---: |
| Selected model-backed receipts | 44 |
| Completed (verified receipt) | 44 |
| Receiptless outcomes | Excluded |
| Receipts re-verified locally from bundles | 44 / 44 |
| Claim values corrected by the protocol | 44 |
| Retries requested after a dispute | 4 |
| Adjudications ruled | 4 |
| Model calls recorded | 176 |

## Runs

| Run | Dataset | Question | Status | Result | Model calls | Corrections | Retries | Local bundle verify |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `run_9be9faf8b3f3-p11` | demo | What was revenue in December 2026 for enterprise customers? | COMPLETED | $23,662.89 (part 12) | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p10` | demo | What was revenue in November 2026 for enterprise customers? | COMPLETED | $22,930.89 (part 11) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p9` | demo | What was revenue in October 2026 for enterprise customers? | COMPLETED | $13,497.58 (part 10) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p8` | demo | What was revenue in September 2026 for enterprise customers? | COMPLETED | $17,624.01 (part 9) | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p7` | demo | What was revenue in August 2026 for enterprise customers? | COMPLETED | $37,819.49 | 14 | 1 | 2 | VERIFIED (25/25 checks) |
| `run_9be9faf8b3f3-p6` | demo | What was revenue in July 2026 for enterprise customers? | COMPLETED | $42,210.08 (part 7) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p5` | demo | What was revenue in June 2026 for enterprise customers? | COMPLETED | $9,717.43 (part 6) | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p4` | demo | What was revenue in May 2026 for enterprise customers? | COMPLETED | $21,836.37 (part 5) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p3` | demo | What was revenue in April 2026 for enterprise customers? | COMPLETED | $19,813.68 (part 4) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3-p2` | demo | What was revenue in March 2026 for enterprise customers? | COMPLETED | $27,983.67 (part 3) | 8 | 1 | 1 | VERIFIED (25/25 checks) |
| `run_9be9faf8b3f3-p1` | demo | What was revenue in February 2026 for enterprise customers? | COMPLETED | $12,753.00 (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_9be9faf8b3f3` | demo | What was the monthly trend of net revenue in 2026 for enterprise customers? | COMPLETED | monthly trend: 12 points, 30,357.75 -> 23,662.89 (down) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c40decbf44d7-p2` | demo | refund rate in Q3 for smb customers? | COMPLETED | 4.59% (part 3) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_eeac663e8f50` | demo | What was the refund rate in Q2 2026 for smb customers? | COMPLETED | 2.15% | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c40decbf44d7-p1` | demo | refund rate in Q3 for midmarket customers? | COMPLETED | 2.60% (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c40decbf44d7` | demo | Which segment had the highest refund rate in Q3? | COMPLETED | highest segment: smb 4.59 > enterprise 3.72 > midmarket 2.60 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_0e86c3764d17` | demo | What was the refund rate in Q3 2026 for enterprise customers? | COMPLETED | 3.72% | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_06ab205d5cd2` | demo | What was the average order value in Q3 for enterprise customers? | COMPLETED | $1,775.52 | 5 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_f937de1c17e2` | demo | What was the average order value for enterprise customers in Q3? | COMPLETED | $1,775.52 | 8 | 1 | 1 | VERIFIED (25/25 checks) |
| `run_d08a5b8d27ce-p2` | tickets-demo | How many open tickets in Q3 for smb customers? | COMPLETED | 2 tickets (part 3) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_d08a5b8d27ce-p1` | tickets-demo | How many open tickets in Q3 for midmarket customers? | COMPLETED | 3 tickets (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_d08a5b8d27ce` | tickets-demo | How many open tickets by segment in Q3? | COMPLETED | 4 tickets (part 1) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c99644cb17c6-p1` | demo | What was net revenue in Q3 2026 for enterprise customers? | COMPLETED | $97,653.58 (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c99644cb17c6` | demo | How much did net revenue change from Q2 to Q3 for enterprise customers? | COMPLETED | Q2 2026 51,367.48, Q3 2026 97,653.58 (delta 46,286.10) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_e674d96d7cf1-p2` | demo | How many orders were there in Q3 for smb customers? | COMPLETED | 52 orders (part 3) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_e674d96d7cf1-p1` | demo | How many orders were there in Q3 for midmarket customers? | COMPLETED | 62 orders (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_e674d96d7cf1` | demo | How many orders were there by segment in Q3? | COMPLETED | 55 orders (part 1) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_db96ce129a10-p2` | demo | net revenue in Q3 for APAC ? | COMPLETED | $91,963.99 (part 3) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_fe5d25198765` | tickets-demo | What were the support hours in Q3 for smb customers? | COMPLETED | 8.50 hours | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c77fb7ed9205` | demo-saas | What is the current MRR for smb accounts? | COMPLETED | $58,580.04 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_db96ce129a10-p1` | demo | net revenue in Q3 for EMEA ? | COMPLETED | $110,155.17 (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_db96ce129a10` | demo | Which region had the highest net revenue in Q3? | COMPLETED | highest region: EMEA 110,155.17 > APAC 91,963.99 > NA 91,362.19 | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_f32ee8208587-p1` | demo | What was net revenue in Q3 2026 for smb customers? | COMPLETED | $88,172.10 (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_f32ee8208587` | demo | Compare net revenue for enterprise and smb in Q3 | COMPLETED | enterprise 97,653.58, smb 88,172.10 (delta -9,481.48) | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_8d42d288291f` | demo | How many orders were there in Q3 2026 for enterprise customers? | COMPLETED | 55 orders | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_b63db4b49b97` | demo | What was net revenue in Q1 2026 for smb customers? | COMPLETED | $49,066.38 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_14c5c35522a6` | demo | What was net revenue in Q4 2026 for enterprise customers? | COMPLETED | $60,091.36 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_eb0cbd327631` | live-deals-demo | How many live deals in Q3 for enterprise customers? | COMPLETED | 2 deals | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_9f49b9caea3d` | live-deals-demo | How many live deals in Q3 for enterprise customers? | COMPLETED | 2 deals | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_03cdbb459692` | live-deals-demo | How many live deals in Q3 for enterprise customers? | COMPLETED | 2 deals | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_13b63d81356d` | demo | What was net revenue in Q2 for midmarket customers? | COMPLETED | $70,112.89 | 6 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_48d6947d2d39` | demo | What was net revenue in Q3? | COMPLETED | $293,481.35 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_0c3922f2ba05` | demo | What was net revenue in Q3 for smb customers? | COMPLETED | $88,172.10 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_31960e12fefa` | demo | What was net revenue in Q3 for enterprise customers? | COMPLETED | $97,653.58 | 4 | 1 | 0 | VERIFIED (17/17 checks) |

## Adjudicated disputes in online runs

These runs show the protocol catching a wrong first attempt on the live model: a `DISPUTED` verdict was adjudicated, the analyst retried, and the accepted receipt re-executes and hash-checks the rejected step as well.

| Run | Dataset | Question | Verdicts | Retries | Receipt checks re-verified |
| --- | --- | --- | --- | ---: | --- |
| `run_9be9faf8b3f3-p7` | demo | What was revenue in August 2026 for enterprise customers? | DISPUTED, DISPUTED, ACCEPTED, ACCEPTED | 2 | VERIFIED (25/25 checks) |
| `run_9be9faf8b3f3-p2` | demo | What was revenue in March 2026 for enterprise customers? | DISPUTED, ACCEPTED | 1 | VERIFIED (25/25 checks) |
| `run_f937de1c17e2` | demo | What was the average order value for enterprise customers in Q3? | DISPUTED, ACCEPTED | 1 | VERIFIED (25/25 checks) |

## What this shows, and what it does not

- The seeded datasets are synthetic and labelled as such; this is evidence that a real hosted model's plan, SQL and stated answer run through the protocol and that every accepted receipt re-verifies, not evidence about real company data.
- The model is a free gateway model and its behaviour varies between runs; the protocol's guarantee is fail-safe (no publication without an agreeing second method and passing checks), not that the model is always right.
- A receipt whose `model_mode` is `online` proves the HTTP model gateway was used for the recorded calls; the full prompt/response text is not stored.
