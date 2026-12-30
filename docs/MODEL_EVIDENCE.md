# Real-model evidence

Captured 2026-12-30T17:49:37Z from the live instance <http://127.0.0.1:8000> by `scripts/model_evidence.py` (GET-only).

- Service reports `model: online`, `model_name: cheaperinference/beam-contributor`, backend `duckdb`.
- Selection uses receipt mode (`online` or `online-fallback`) when available, then the configured model, then `model.called` events. An explicit `offline-policy` mode or, absent a mode, an `offline-policy` configuration excludes the run. Configuration alone does not establish that a call occurred.
- `receipts re-verified locally` means the run's downloadable bundle was extracted on this machine and `crosscheck verify receipt.json --dataset data` returned `RECEIPT VERIFIED` against the sealed CSV snapshot (`CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json` when the bundle carries a contract, as its README.txt says).

## Coverage

**25 top-level online-model runs**: 23 completed, 2 escalated, 0 other. Receiptless outcomes count toward coverage.

`/api/runs?limit=200` returned 58 records. Excluded: 24 `-pN` children and 9 top-level runs classified as `offline-policy` (the default without online evidence). Event counts cover only the selected top-level IDs.

[Two recorded disputes](FAQ.md#which-errors-did-crosscheck-catch): the model's join omitted $19,201 in March revenue (`run_9be9faf8b3f3-p2`, excluded child). The top-level AOV dispute (`run_f937de1c17e2`) came from Crosscheck selecting revenue despite the correct AOV in the SQL result.

## Summary

| Measure | Value |
| --- | ---: |
| Online-model runs recorded | 25 |
| Completed | 23 |
| Escalated | 2 |
| Other status | 0 |
| Receipts | 23 |
| Receipts re-verified locally from bundles | 23 / 23 |
| Claim values corrected by the protocol | 25 |
| Retries requested after a dispute | 1 |
| Adjudications ruled | 1 |
| Model calls recorded | 102 |

## Runs

| Run | Dataset | Question | Status | Result | Model calls | Corrections | Retries | Local bundle verify |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `run_9be9faf8b3f3` | demo | What was the monthly trend of net revenue in 2026 for enterprise customers? | COMPLETED | monthly trend: 12 points, 30,357.75 -> 23,662.89 (down) | 3 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_eeac663e8f50` | demo | What was the refund rate in Q2 2026 for smb customers? | COMPLETED | 2.15% | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_c40decbf44d7` | demo | Which segment had the highest refund rate in Q3? | COMPLETED | highest segment: smb 4.59 > enterprise 3.72 > midmarket 2.60 | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_0e86c3764d17` | demo | What was the refund rate in Q3 2026 for enterprise customers? | COMPLETED | 3.72% | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_06ab205d5cd2` | demo | What was the average order value in Q3 for enterprise customers? | COMPLETED | $1,775.52 | 5 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_f937de1c17e2` | demo | What was the average order value for enterprise customers in Q3? | COMPLETED | $1,775.52 | 8 | 1 | 1 | VERIFIED (26/26 checks) |
| `run_d08a5b8d27ce` | tickets-demo | How many open tickets by segment in Q3? | COMPLETED | 4 tickets (part 1) | 3 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_c99644cb17c6` | demo | How much did net revenue change from Q2 to Q3 for enterprise customers? | COMPLETED | Q2 2026 51,367.48, Q3 2026 97,653.58 (delta 46,286.10) | 3 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_e674d96d7cf1` | demo | How many orders were there by segment in Q3? | COMPLETED | 55 orders (part 1) | 3 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_fe5d25198765` | tickets-demo | What were the support hours in Q3 for smb customers? | COMPLETED | 8.50 hours | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_c77fb7ed9205` | demo-saas | What is the current MRR for smb accounts? | COMPLETED | $58,580.04 | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_db96ce129a10` | demo | Which region had the highest net revenue in Q3? | COMPLETED | highest region: EMEA 110,155.17 > APAC 91,963.99 > NA 91,362.19 | 3 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_f32ee8208587` | demo | Compare net revenue for enterprise and smb in Q3 | COMPLETED | enterprise 97,653.58, smb 88,172.10 (delta -9,481.48) | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_8d42d288291f` | demo | How many orders were there in Q3 2026 for enterprise customers? | COMPLETED | 55 orders | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_b63db4b49b97` | demo | What was net revenue in Q1 2026 for smb customers? | COMPLETED | $49,066.38 | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_14c5c35522a6` | demo | What was net revenue in Q4 2026 for enterprise customers? | COMPLETED | $60,091.36 | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_eb0cbd327631` | live-deals-demo | How many live deals in Q3 for enterprise customers? | COMPLETED | 2 deals | 4 | 1 | 0 | VERIFIED (19/19 checks) |
| `run_88abc47cda50` | live-deals-demo | How many live deals in Q3 for enterprise customers? | ESCALATED | the answer disagrees with the labelled reconciliation control total (3.00); source: operator control total (live self-serve demo) | 4 | 1 | 0 | no receipt |
| `run_9f49b9caea3d` | live-deals-demo | How many live deals in Q3 for enterprise customers? | COMPLETED | 2 deals | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_03cdbb459692` | live-deals-demo | How many live deals in Q3 for enterprise customers? | COMPLETED | 2 deals | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_df2f458bffea` | demo | What was net revenue in Q3 for completed midmarket customers? | ESCALATED | the answer disagrees with the labelled reconciliation control total (91,500.00); the demo fixture is synthetic, not a real GL | 4 | 1 | 0 | no receipt |
| `run_13b63d81356d` | demo | What was net revenue in Q2 for midmarket customers? | COMPLETED | $70,112.89 | 6 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_48d6947d2d39` | demo | What was net revenue in Q3? | COMPLETED | $293,481.35 | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_0c3922f2ba05` | demo | What was net revenue in Q3 for smb customers? | COMPLETED | $88,172.10 | 4 | 1 | 0 | VERIFIED (18/18 checks) |
| `run_31960e12fefa` | demo | What was net revenue in Q3 for enterprise customers? | COMPLETED | $97,653.58 | 4 | 1 | 0 | VERIFIED (18/18 checks) |

## Adjudicated disputes in online runs

These runs show the protocol catching a wrong first attempt on the live model: a `DISPUTED` verdict was adjudicated, the analyst retried, and the accepted receipt re-executes and hash-checks the rejected step as well.

| Run | Dataset | Question | Verdicts | Retries | Receipt checks re-verified |
| --- | --- | --- | --- | ---: | --- |
| `run_f937de1c17e2` | demo | What was the average order value for enterprise customers in Q3? | DISPUTED, ACCEPTED | 1 | VERIFIED (26/26 checks) |

## What this shows, and what it does not

- The seeded datasets are synthetic. This is a snapshot of retained runs, not evidence about real company data or a benchmark of model accuracy.
- Bundle verification measures receipt replay, not the success rate of requests.

## Historical receipt capture

The [2026-12-29 JSON](model-evidence.json) covers 44 receipts, including 21 child
runs. It excludes receiptless escalations. Its 44/44 replay result uses a different
denominator from the 23/23 top-level receipts above.
