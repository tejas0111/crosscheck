# Real-model evidence

Captured 2026-12-29T14:59:37Z from the live instance <https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech> by `scripts/model_evidence.py` (GET-only).

- Service reports `model: online`, `model_name: cheaperinference/beam-contributor`, backend `duckdb`.
- Every row below is a stored run on the live service whose receipt carries `model_mode: online`; the model planned the question, wrote the SQL and stated its answer. Protocol checks, not the model, decide publication.
- `receipts re-verified locally` means the run's downloadable bundle was extracted on this machine and `crosscheck verify receipt.json --dataset data --sqlite` returned `RECEIPT VERIFIED` against the sealed CSV snapshot (`CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json` when the bundle carries a contract, as its README.txt says).

## Summary

| Measure | Value |
| --- | ---: |
| Online-model runs recorded | 19 |
| Completed (verified receipt) | 19 |
| Escalated (no receipt published) | 0 |
| Receipts re-verified locally from bundles | 19 / 19 |
| Claim values corrected by the protocol | 19 |
| Retries requested after a dispute | 0 |
| Adjudications ruled | 0 |
| Model calls recorded | 74 |

## Runs

| Run | Dataset | Question | Status | Result | Model calls | Corrections | Retries | Local bundle verify |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `run_db96ce129a10-p2` | demo | net revenue in Q3 for APAC ? | COMPLETED | $91,963.99 (part 3) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_fe5d25198765` | tickets-demo | What were the support hours in Q3 for smb customers? | COMPLETED | 8.50 hours | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_c77fb7ed9205` | demo-saas | What is the current MRR for smb accounts? | COMPLETED | $58,580.04 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_db96ce129a10-p1` | demo | net revenue in Q3 for EMEA ? | COMPLETED | $110,155.17 (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_db96ce129a10` | demo | Which region had the highest net revenue in Q3? | COMPLETED | highest region: EMEA 110,155.17 > APAC 91,963.99 > NA 91,362.19 | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_f32ee8208587-p1` | demo | What was net revenue in Q3 2026 for smb customers? | COMPLETED | $88,172.10 (part 2) | 3 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_f32ee8208587` | demo | Compare net revenue for enterprise and smb in Q3 | COMPLETED | enterprise 97,653.58, smb 88,172.10 (delta -9,481.48) | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_5e5859d17aad` | demo | What was the average order value in Q3 for enterprise customers? | COMPLETED | $1,775.52 | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_8d42d288291f` | demo | How many orders were there in Q3 2026 for enterprise customers? | COMPLETED | 55 orders | 4 | 1 | 0 | VERIFIED (17/17 checks) |
| `run_bd67c89e9ded` | demo | What was the refund rate in Q3 2026 for enterprise customers? | COMPLETED | 3.72% | 4 | 1 | 0 | VERIFIED (17/17 checks) |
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
