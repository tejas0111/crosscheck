# Real-model evidence

Captured 2026-12-29T16:56:45Z from the live instance <https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech> by `scripts/model_evidence.py` (GET-only).

- Service reports `model: online`, `model_name: cheaperinference/beam-contributor`, backend `duckdb`.
- Every row below is a stored run on the live service whose receipt carries `model_mode: online`; the model planned the question, wrote the SQL and stated its answer. Protocol checks, not the model, decide publication.
- `receipts re-verified locally` means the run's downloadable bundle was extracted on this machine and `crosscheck verify receipt.json --dataset data` returned `RECEIPT VERIFIED` against the sealed CSV snapshot (`CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json` when the bundle carries a contract, as its README.txt says).

## Summary

| Measure | Value |
| --- | ---: |
| Online-model runs recorded | 31 |
| Completed (verified receipt) | 31 |
| Escalated (no receipt published) | 0 |
| Receipts re-verified locally from bundles | 31 / 31 |
| Claim values corrected by the protocol | 31 |
| Retries requested after a dispute | 1 |
| Adjudications ruled | 1 |
| Model calls recorded | 118 |

## Runs

| Run | Dataset | Question | Status | Result | Model calls | Corrections | Retries | Local bundle verify |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `run_eeac663e8f50` | demo | What was the refund rate in Q2 2026 for smb customers? | COMPLETED | 2.15% | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c40decbf44d7-p1` | demo | refund rate in Q3 for midmarket customers? | COMPLETED | 2.60% (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c40decbf44d7` | demo | Which segment had the highest refund rate in Q3? | COMPLETED | 3.72% (part 1) | 4 | 1 | 0 | VERIFIED (17/17 checks) |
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

## What this shows, and what it does not

- The seeded datasets are synthetic and labelled as such; this is evidence that a real hosted model's plan, SQL and stated answer run through the protocol and that every accepted receipt re-verifies, not evidence about real company data.
- The model is a free gateway model and its behaviour varies between runs; the protocol's guarantee is fail-safe (no publication without an agreeing second method and passing checks), not that the model is always right.
- A receipt whose `model_mode` is `online` proves the HTTP model gateway was used for the recorded calls; the full prompt/response text is not stored.
