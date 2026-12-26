# Judge pack - two minutes

> For judges skimming many submissions. Everything here is verifiable in this repository.

## What it is

**Crosscheck** is the verification layer your analytics agent calls. An analyst agent
proposes a number with the SQL that produced it; a verifier agent must re-derive the same
number by a **different method**; if they disagree, an adjudicator rules on the artifacts
and the analyst retries - or the run escalates and publishes nothing. Accepted answers ship
with a sealed, re-runnable receipt.

One sentence to remember: **a number is published only when a second method re-derives
it - and anyone can try to forge the receipt.** In the live free-model run
(`run_31960e12fefa`, `model_mode: online`) the model wrote the plan and SQL, the protocol
corrected its claim to the artifact, and the verifier reproduced **$97,653.58** from 131
raw rows: accepted on attempt 1. In the offline-policy walkthrough and sample receipt, the
same protocol catches a join fan-out that misses by $18,069.05.

**The 20-second proof:** open `/verify` in the live deployment (or
`/verify?run=run_31960e12fefa` for the live run's receipt). The default sample receipt
passes 25/25 checks; the live run's receipt passes 17/17. Click **Edit the answer (+$1)**
with re-seal on: the checksum recomputes, then `signature` and `answer` fail (23/25 on
the sample, 15/17 on the live receipt). Hosted receipts are Ed25519-signed; the public
key is `config/receipt-public-key.pem`. Restore returns to verified. The verifier is
stateless: `POST /api/verify` takes JSON and the dataset hash, not a stored run.

## The one thing to watch

The demo dataset contains a real join fan-out. In one run:

| | Analyst (SQL) | Verifier (row-level) |
| --- | ---: | ---: |
| Net revenue | $115,722.63 | $97,653.58 |
| Rows | 150 | 131 item rows |
| Orders with multiple refunds | - | 8 |

The adjudicator's ruling is generated from those artifacts, names the join as the culprit,
and the retry lands exactly on $97,653.58. The same rule catches an order count
(150 joined rows vs 55 orders) and an average order value ($771.48 vs $1,775.52).

**Scene two - unanimous agents can still be wrong:** Q3 completed midmarket revenue is computed as
$93,097.63 by both methods. A labelled synthetic ledger control total of $91,500.00
disagrees, so the run escalates with **no receipt**. Scene three is the `/verify` tamper
lab. Expected outputs and commands: [`docs/SCENARIOS.md`](SCENARIOS.md).

## Run it (60 seconds)

```bash
docker compose up --build      # http://localhost:8000 (demo packs + ledger scene loaded)
# or
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev]"
bash scripts/verify.sh         # lint, types, 941 tests, a real run + receipt, MCP
CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json \
CROSSCHECK_RECONCILIATION=config/reconciliation.example.json \
  .venv/bin/crosscheck serve --port 8000
```

No API key is needed. The live console is at `/console`, the tamper lab is at `/verify`;
`docs/SCENARIOS.md` gives the three scenes and expected outputs. `docs/demo/` has the
narrated demo, the 2:07 technical walkthrough, and captions/transcripts for both.

## Rubric map

| Criterion (weight) | Where the evidence is |
| --- | --- |
| **Technical Architecture & Engineering Depth (35%)** | `docs/ARCHITECTURE.md` (protocol, event sourcing, data model, trust boundaries) · `src/crosscheck/protocol.py` (invariants) · `orchestrator.py` (budgets, retries, adjudication, resume) · `tools/sql.py` + `tools/recompute.py` (two real methods) · `agents/` (typed contracts, repair loop) · `docs/adr/` (6 decisions) · 941 tests, ruff + mypy clean |
| **Innovation & Originality (25%)** | The cross-examination protocol: independent method enforced by the protocol, artifact-grounded adjudication, targeted retry, and a receipt that re-executes the *rejected* attempt too (`docs/adr/0001`, `0003`). Differentiated from all 12 surveyed products (`docs/research/competitors.md`). |
| **Real-World Utility & Scalability (25%)** | A named user in `docs/PRODUCT_SPEC.md`; five built-in metrics across two packs; dataset uploads with validation; the audit-receipt framing (`docs/research/ai-act-record-keeping.md`, explicitly not a compliance claim); dispute-to-training-data export (`training.py`); MCP server + Python SDK; measured performance in `docs/BENCHMARK.md`. |
| **Execution & Demo Clarity (15%)** | Landing page, console, eight docs pages, a 80.0-second narrated live-model video (`docs/demo/`), a Docker one-liner, and `docs/REPRODUCE.md`. |

## What is genuinely different

| Common pattern | What it actually does | Crosscheck |
| --- | --- | --- |
| Self-consistency | Samples the same model and votes | Requires a **different method**, enforced by the protocol |
| LLM-as-judge | A model gives an opinion on prose | The adjudicator rules on artifacts: row counts, hashes, two computed values |
| Agent debate | Agents chat until convergence | A typed state machine with invariants; convergence is not acceptance |
| Logging | You watch what happened | Acceptance is gated on independent reproduction, and the receipt is re-runnable |

## Honest limits

- The hero film and Pages replay use a real live run of a free model
  (`cheaperinference/beam-contributor`, `run_31960e12fefa`, `model_mode: online`; see
  `docs/ONLINE_DEMO.md`). The 3-minute technical walkthrough was recorded earlier under the
  deterministic offline policy and keeps its `OFFLINE POLICY - NO MODEL KEY` badge. The
  free-model provider can be rate-limited; `tests/test_llm_path.py` and
  `tests/test_online_http.py` exercise the model path without it.
- The independent method is **same-author** - structurally different (SQL engine vs a plain
  Python row walk), not independently sourced.
- The built-in packs cover warehouse metrics (net revenue, order count, AOV and refund
  rate) and SaaS MRR. Other schemas require declared metrics, as in `data/tickets-demo`.
  DuckDB is the default; live PostgreSQL requires the `postgres` extra and
  `CROSSCHECK_POSTGRES_DSN`. Neither Snowflake nor BigQuery is supported.
- The review URL runs while the review sandbox runs; `docker compose` is the durable
  path. The ledger control total in scene two is a labelled synthetic fixture, not a real
  customer GL.

## Questions

`docs/FAQ.md` answers the ones judges usually ask - multi-agent or not, where the model is,
what is new, scale, security, trust in the numbers, business model - including the
uncomfortable ones.

## Where to look if you have one more minute

1. `src/crosscheck/protocol.py` - the invariants (short).
2. `tests/test_e2e.py` - the disputed run, the crash-resume, the receipt that proves the correction.
3. `docs/JUDGES.md` - the three-persona self-assessment and the scorecard.
