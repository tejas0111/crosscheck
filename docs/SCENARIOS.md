# Four demo scenes

## See the correction in 30 seconds

**A live model's SQL dropped $19,201 from March enterprise revenue.** Its inner join
counted only orders with refunds, returning **$8,782.67**. Crosscheck independently
calculated **$27,983.67**. The adjudicator identified the faulty join, and the retry
used a `LEFT JOIN` to include orders without refunds. Both methods then agreed.

Open the [March report](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report) at **Rejected attempt**,
compare the SQL in the [event log](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/events.json), or
[replay both attempts](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_9be9faf8b3f3-p2) (26/26 portable checks).
This is part 3 of the recorded 2026 monthly trend. The child run `run_9be9faf8b3f3-p2`
is excluded from top-level counts. The Pages film shows a different run,
`run_31960e12fefa`, where revenue passed on attempt one without a dispute.

The four scenes below use synthetic data. To reproduce a dispute without a key,
use scene one. It demonstrates a different error (join fan-out).


- With no model endpoint configured, runs use the deterministic **offline policy**; the
  fan-out scene below is that policy's first query (also recorded in the technical
  walkthrough, the sample receipt, and `web/assets/sample-receipt.json`).
- With a real model configured (the live deployment used a free model,
  `cheaperinference/beam-contributor`), the model writes the plan and SQL and the
  protocol checks it; the live run `run_31960e12fefa` was `ACCEPTED` on attempt 1 at
  $97,653.58 (`model_mode: online`, receipt verified).
- The ledger control total in scene two is a **labelled synthetic fixture** in
  `config/reconciliation.example.json`; it is not a real customer's GL. Both modes load:
  `CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json` and
  `CROSSCHECK_RECONCILIATION=config/reconciliation.example.json` on the live service.

## 1. Catch the fan-out (methods disagree -> verified retry)

From the checkout with the Python CLI installed and its environment activated:

```bash
unset CROSSCHECK_MODEL_BASE_URL
crosscheck run "What was net revenue in Q3 for enterprise customers?" --dataset data/demo
```

- Analyst SQL joins `refunds` before aggregating and reports **$115,722.63** (150 joined
  rows vs 131 item rows).
- Independent per-order recompute gets **$97,653.58**.
- Verdict: `DISPUTED`. The adjudicator names the join, the analyst retries, both methods
  agree, and only then is the answer published with a receipt.

To inspect both calculations and check the event chain for a fresh local run:

```bash
CROSSCHECK_DB=scene.db crosscheck run "What was net revenue in Q3 for enterprise customers?" --dataset data/demo --json > scene.json
crosscheck verify scene.json --dataset data/demo --db scene.db
```

Look for `rejected[0].sql.value`, `accepted[0].sql.value` and `events.chain-valid`.
Without `--db`, verification still replays both calculations but cannot inspect the log.
The ruling check covers structure, not the quality of the adjudicator's reasoning.

## 2. Both methods agree, the ledger says no (unanimous agents are not truth)

```bash
CROSSCHECK_RECONCILIATION=config/reconciliation.example.json \
  crosscheck run "What was net revenue in Q3 for completed midmarket customers?" --dataset data/demo
```

- In offline-policy runs the opening SQL is disputed and retried; SQL and recompute then
  both agree on **$93,097.63**. In the live free-model run `run_df2f458bffea` both
  methods agreed on the first pass at **$93,097.63** (the receipt is still withheld).
- The configured reconciliation control total is **$91,500.00** (labelled synthetic fixture in the demo config).
- The run **escalates with no receipt**:
  `the answer disagrees with the labelled reconciliation control total (91,500.00); the demo fixture is synthetic, not a real GL`.
- The enterprise Q3 question above is unaffected and still verifies.

This is the answer to the "same-author methods share a blind spot" objection: when a
finance team supplies an independent GL/ledger control, even unanimous agreement cannot
override it. Without an operator-supplied control the limit remains, and is stated in
`README.md`.

## 3. Forge the receipt (re-seal it; re-execution still rejects it)

Open `/verify` on the live deployment (or `serve` locally). It loads
`web/assets/sample-receipt.json`, a real sealed run, and verifies it statelessly:
**26/26 checks passed** (signature included). Then:

1. Press **Edit the answer (+$1)**. With **Re-seal after tampering** checked, the page
   calls `POST /api/receipts/seal` to recompute the checksum (a checksum is public; it is
   not a signature), then `POST /api/verify`.
2. The verdict becomes **REJECTED** with **24/26 checks passed** (two failed): the `seal`
   check passes, `signature` fails (the body changed after the issuer signed it), and
   `answer` fails with `answer 97,654.58 vs evidence 97,653.58`. Editing a step or the
   question fails the signature, the re-executed step or `question.binds-metric` too.
3. **Restore the real receipt** returns to verified. The same page accepts
   `/verify?run=<run_id>` from the Runs table and can load the latest completed run.

The verifier takes JSON and the dataset hash; it does not consult a stored run. The seal
endpoint exists only so the lab can demonstrate the distinction between a checksum
(something anyone can recompute) and re-execution against the dataset.

## 4. External oracle path (one command, labelled fixture)

```bash
python scripts/oracle_demo.py
```

This stages the synthetic plumbing fixture from `scripts/make_demo_oracle.py`, runs the
enterprise Q3 question with `require_oracle=True`, and re-verifies the sealed receipt
against the oracle. Expected lines include `assurance: independent-source`,
`oracle agrees: True`, `checks: ... passed`, and `RECEIPT VERIFIED`. It demonstrates
the exact `CROSSCHECK_ORACLE_DATASET` / `CROSSCHECK_REQUIRE_ORACLE=1` path a production
deployment uses with its own separately produced ledger extract. The fixture is a
reformatted copy of the seed data, not an externally certified ledger.

## What is intentionally not here

- No real customer ledger, pilot or payment is claimed. The GL control is synthetic and
  labelled.
- The live-model hero film and replay use a real free-model run
  (`run_31960e12fefa`, `model_mode: online`). The deterministic offline policy remains a
  labelled fallback and is used by the older technical walkthrough.
