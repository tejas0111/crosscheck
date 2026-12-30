# Online model paths: a real live run, and a scripted simulation

Given the choice between running Crosscheck with **zero API keys** and running it with an
online model, the zero-key paths are the fastest and most reliable for evaluation:

- **No model key / offline policy (default when `CROSSCHECK_MODEL_BASE_URL` is empty):**
  `bash scripts/verify.sh`, the local console (`/console`) and tamper lab (`/verify`), and
  `docker compose up --build`. The deterministic protocol — independent-method checks,
  randomized challenge copies, artifact checks and receipt signature verification — works
  with no provider and is provider-independent.
- **Scripted loopback simulation, no provider account:** `python scripts/online_demo.py`
  exercises the HTTP gateway transport and schema validation with scripted replies; it
  uses no key and does not measure model reasoning (see below).
- **External-oracle plumbing demo, no key:** `python scripts/oracle_demo.py` runs against
  a clearly labelled synthetic fixture.
- **Static fallback if the temporary hosted sandbox is slow, cold or unavailable:** the
  GitHub Pages replay needs no backend but only displays the recorded live run/sample
  receipt; run the local quickstart for the interactive console and `/verify` lab.
  Current live-surface status is tracked in the project status ledger
  [`docs/STATE.md`](STATE.md); no uptime is promised.

**Online model runs need an OpenAI-compatible gateway:** `CROSSCHECK_MODEL_BASE_URL` is
the only variable required to turn it on. `CROSSCHECK_MODEL` is optional (defaults to
`gpt-4o-mini`), and `CROSSCHECK_MODEL_API_KEY` is optional (if empty, no `Authorization`
header is sent; most hosted providers require a key, while keyless local endpoints can
omit it). Free-tier quotas can be exhausted: the originally configured OpenRouter free
key returned HTTP 429 (daily free-model limit) when the recorded run was made, so the run
used another free provider. Free-tier availability is not guaranteed; supply your own
free model/key if needed. `CROSSCHECK_MODEL_FALLBACK=none` (the default) fails closed on
model errors; `policy` opts into the labelled `online-fallback` mode. Either way,
deterministic protocol checks do not depend on the provider.

For selected online and fallback receipts (including child runs, excluding receiptless
escalations) and the separate stored-run coverage check, see [`MODEL_EVIDENCE.md`](MODEL_EVIDENCE.md) and
[`model-evidence.json`](model-evidence.json); regenerate the receipt table only with
`python scripts/model_evidence.py --base-url <live-url> --json ... --md ...`.

Check counts below are from the recorded demos. The current verifier adds
`external_truth.consistent`: with default settings, the portable receipt for
`run_31960e12fefa` passes 18/18 checks (16/18 after adding $1 and re-sealing),
and the signed sample passes 26/26. Stored verification also checks event provenance.

## Real live free-model run (recorded 26 Dec 2026)

The running service has completed real runs through an OpenAI-compatible gateway using a
**free model** (`cheaperinference/beam-contributor`). The endpoint and key are supplied
only through environment variables (never committed, never logged); `/api/health`
reports `"model":"online","model_name":"cheaperinference/beam-contributor"`.

**A live model's SQL dropped $19,201 from March enterprise revenue.** Its inner join
counted only orders with refunds, returning **$8,782.67**. Crosscheck independently
calculated **$27,983.67**. The adjudicator identified the faulty join, and the retry
used a `LEFT JOIN` to include orders without refunds. Both methods then agreed.

Open the [March report](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report) at **Rejected attempt**,
compare the SQL in the [event log](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/events.json), or
[replay both attempts](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_9be9faf8b3f3-p2) (26/26 portable checks).
This is part 3 of the recorded 2026 monthly trend. The child run `run_9be9faf8b3f3-p2`
is excluded from top-level counts.

**[Q3 average order value](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_f937de1c17e2/report) was an extraction error.**
The model's SQL returned revenue, order count and the correct AOV. Crosscheck initially
selected the revenue column, producing a **$97,653.58** AOV claim. Independent
verification caught the mismatch; a single-column retry verified **$1,775.52**.

First-pass run `run_31960e12fefa` on the shipped demo data:

- question: "What was net revenue in Q3 for enterprise customers?"
- four live model calls recorded as `model.called` (planner, analyst, verifier twice)
- the analyst claim was corrected to its SQL artifact: **$97,653.58**
- the verifier re-derived **$97,653.58** from 131 item rows / 20 refunds
- verdict **ACCEPTED**, attempts **1**, delta **$0.00**
- receipt `10453071236385f9d1ebfb4a7d856453778816238e90d8388a421019e564ad7e`,
  `model_mode: online`; `POST /api/runs/run_31960e12fefa/verify` returns `ok: true`
- loading that receipt in `/verify?run=run_31960e12fefa`, editing the answer by `+$1`
  and re-sealing it is **REJECTED** ("Forgery caught: 2 of 17 checks failed", failing
  `signature` and `answer`). This receipt has no rejected steps or rulings. Editing
  `model_mode`/`events_hash` and re-sealing fails `signature`. Hosted receipts are Ed25519-signed; the public key is
  `config/receipt-public-key.pem` (private key lives only in the operator environment).

Real run `run_df2f458bffea` ("Q3 completed midmarket") shows the block: both methods
agree on **$93,097.63**, then the run **ESCALATES** with no receipt because the labelled
reconciliation control total ($91,500.00) disagrees (the shipped demo fixture is
synthetic, not a real GL).

Committed evidence: `web/assets/demo-run.json` (exported run/events/receipt),
`assets/video/shots/live-*.png`, `docs/screenshots/console-live.png`,
`docs/screenshots/verify-live-tamper.png`, and the 80.0 s hero film
(`docs/demo/crosscheck-demo.mp4`).

### Serve with any OpenAI-compatible model

```sh
export CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json
export CROSSCHECK_RECONCILIATION=config/reconciliation.example.json
export CROSSCHECK_MODEL_BASE_URL=https://<openai-compatible-gateway>/v1
export CROSSCHECK_MODEL_API_KEY=...        # environment only; never commit
export CROSSCHECK_MODEL=<free-model-name>
export CROSSCHECK_MODEL_TIMEOUT=120
export CROSSCHECK_MAX_WALL_SECONDS=300
.venv/bin/crosscheck serve --port 8000
```

`scripts/live_model_demo.py` runs one question against the configured endpoint and prints
the verified receipt. `CROSSCHECK_MODEL_FALLBACK=none` makes a failed model call fail
closed (no answer) instead of silently switching to the deterministic offline policy;
`policy` opts into the labelled `online-fallback` mode.

Note: the free-model quota of the originally configured OpenRouter key was exhausted
(HTTP 429, daily free-model limit) when this was recorded, so the live run used another
free OpenAI-compatible provider. Free-tier availability is not guaranteed; use your own
free model/key if needed. The deterministic protocol checks are provider-independent, and
the offline policy needs no key at all (see the top of this page for zero-key paths).

## Self-serve metric contract + uploaded CSV, verified live (26 Dec 2026)

The review deployment keeps `CROSSCHECK_ALLOW_LOCAL_DATASETS=1` on its disposable
sandbox (the console shows a **Disposable review sandbox** banner whenever anonymous
local mutations are enabled) and runs with `CROSSCHECK_MODEL_FALLBACK=policy` so a
flaky free-model reply degrades to a labelled `online-fallback` run instead of a bare
FAILED run; durable deployments keep `none` (fail closed). The whole workflow runs from
the console's **Define a metric** and **Upload CSVs** controls (or the API):

1. `POST /api/metrics/contracts` registered `live_deals` (table `deals`, SQL count
   template + independent row walk; keyword `live deals`; statuses `open`, `won`).
2. `POST /api/datasets` uploaded `deals.csv` as dataset `live-deals-demo` and returned
   `metrics: ["live_deals"]`.
3. Live free-model run `run_03cdbb459692` answered *"How many live deals in Q3 for
   enterprise customers?"* with **2 deals**, `model_mode: online`, accepted on attempt 1.
   `POST /api/runs/run_03cdbb459692/verify` → `ok: true`, **20/20** checks,
   `provenance_checked: true` (the planner and analyst prompts now carry the declared
   metric catalog/keywords/statuses and the universal filter-key rules; the model's plan
   is still checked against the deterministic intent parser before it runs).
4. Receipts for declared metrics carry the same Ed25519 signature and challenge-copy
   derivation checks as the built-ins. The durable deployment should use
   `CROSSCHECK_API_TOKEN` instead of allowing anonymous local dataset changes.

### Self-serve control totals (live)

`POST /api/reconciliation/totals` (or the console's **Set control total** control) binds
a dataset sha256 + metric + filter slice to an operator-supplied total, persisted in
`<data_dir>/reconciliation.json` and merged ahead of the env file. On the uploaded
`live-deals-demo` slice (`live_deals`, enterprise Q3 2026):

- setting a wrong control total `3.00` → live run **`run_88abc47cda50` ESCALATED**
  with `the answer disagrees with the labelled reconciliation control total (3.00);
  source: operator control total (live self-serve demo)` and published no receipt.
  Runtime totals no longer borrow the synthetic demo-fixture suffix; the shipped
  ledger fixture still names itself synthetic;
- replacing it with `2.00` → sealed-control run **`run_eb0cbd327631` COMPLETED** at
  **2 deals**, stored verify **21/21**, portable verify **18/18**, both including
  `reconciliation.external` (`sealed labelled control total 2.00 vs receipt 2.00`;
  receipt carries `reconciliation_expected: 2.0`).

Runtime totals override env-file entries for the same slice; a mismatch vetoes
publication. The accepted receipt seals the applied `reconciliation_expected` total, and
verification checks that sealed number: a later control-total edit applies to new runs
but can neither validate nor invalidate older receipts (legacy receipts without the field
do not carry `reconciliation.external`). The gate matches metric/dataset mutations (API
token on production; local flag on the disposable review sandbox). This remains an
operator-supplied check, not an ERP/GL connector.

## Portable verification bundle

`GET /api/runs/{id}/bundle` (console **Download bundle**) returns a zip with
`receipt.json`, the sealed `data/*.csv` snapshot, `metric_contracts.json` for declared
metrics and a README command. Extracting and running `crosscheck verify receipt.json
--dataset data` in a fresh process reproduces `RECEIPT VERIFIED` with no database or
network; for a custom-contract run the test deletes the uploaded dataset first, proving
the snapshot + contract in the bundle are sufficient.

## Scripted loopback simulation (not a real LLM)

`scripts/online_demo.py` exercises the HTTP gateway without any provider account or API
key, and is not the real-model path. **`model_mode: online` there only means Crosscheck
used its HTTP gateway**; the
replies are scripted for one question on the bundled dataset. In JSON mode the banner
goes to stderr and stdout contains one object with `scripted_simulation: true`.

```sh
python scripts/online_demo.py
python scripts/online_demo.py --json
```

It starts a temporary server on `127.0.0.1` with an OS-assigned port. The Planner,
Analyst, Verifier and Adjudicator call `POST /v1/chat/completions`; the server shuts
down before receipt verification. The scripted path initially states $999.00, gets
corrected to the SQL artifact, and after a fan-out dispute the verifier finds
$97,653.58; verification re-executes the sealed query on challenge copies
(`Receipt verification: PASS` / `verified: true`). It tests transport, schema validation,
SQL execution, correction and receipt replay; it does not measure model reasoning.
