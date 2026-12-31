# Judge pack — two minutes

For judges skimming many submissions. Everything here is verifiable in this repository.
Current project status, live-surface notes and open work are tracked in the live ledger
[`docs/STATE.md`](STATE.md).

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

If the host is unavailable, follow [scene one](SCENARIOS.md) locally after setup.

**What passed?** Both methods used the same synthetic snapshot and definition, with
no independent ledger check. Q3 enterprise revenue (`booked-all-statuses-v1`) includes
three cancelled and five refunded orders: **$97,653.58** versus **$89,558.33** if you
ask for “completed enterprise customers.” For custom metrics, load an approved
[contract](../config/metrics.example.json) via `CROSSCHECK_METRIC_CONTRACTS`. To block
publication on a mismatch, supply independent totals by snapshot, metric and filters
via `CROSSCHECK_RECONCILIATION` ([synthetic example](../config/reconciliation.example.json)).

**Audit sharing:** bundles contain the full raw snapshot, including customer IDs.
Restrict them to authorized reviewers. Share screened `GET /api/runs/{id}/receipt`
JSON for inspection without CSVs. A trusted key can authenticate a signed receipt;
replaying the calculations requires matching data.

**Walkthrough correction (1:10–1:24):** `verify` checks ruling counts and nonempty
critiques, not the judgment. The ZIP has no event log. Add `--db` with the original
run database to check the chain, event digest and stored provenance ([details](FAQ.md)).

## Start here: zero keys vs online model

**You need no API key to evaluate Crosscheck.** The deterministic offline policy runs
the full protocol locally, and every receipt check — independent-method enforcement,
randomized challenge copies, artifact checks and Ed25519 signature verification — is
provider-independent:

```bash
docker compose up --build      # http://localhost:8000; no model env vars needed
# or, from a checkout:
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev,signing]"
bash scripts/verify.sh
```

No-key paths worth trying first: the local console and `/verify` tamper lab above;
`python scripts/online_demo.py` (a scripted loopback HTTP simulation that needs no
provider account or key, and says so in its banner); and
`python scripts/oracle_demo.py` (external-oracle flow against a clearly labelled
synthetic fixture). The static GitHub Pages replay also works with no backend, but only
displays the recorded live run and sample receipt (it cannot run the API or the
interactive edit/re-seal/re-verify lab).

**Live model-backed runs:** `CROSSCHECK_MODEL_BASE_URL` is the only variable required to
turn the OpenAI-compatible gateway on. `CROSSCHECK_MODEL` is optional (defaults to
`gpt-4o-mini`), and `CROSSCHECK_MODEL_API_KEY` is optional (omitted from the
`Authorization` header if empty; most hosted providers require a key, while keyless local
endpoints can leave it empty). Free-tier quotas can be exhausted (the original OpenRouter
free key hit HTTP 429, a daily free-model limit, when the recorded run was made), so
free-tier availability is not guaranteed; bring your own free model/key where the
provider needs one. The default `CROSSCHECK_MODEL_FALLBACK=none` fails closed on a model
error; `policy` opts into the labelled `online-fallback` mode. See
[`docs/ONLINE_DEMO.md`](ONLINE_DEMO.md).

**Temporary live URL caveat:** the hosted review sandbox can be cold, slow, or
unavailable during judging. If it does not respond, use the one-command local quickstart
above for the interactive console and `/verify` lab (the static Pages replay only shows
the recorded live run/sample receipt). No uptime is promised; check
[`docs/STATE.md`](STATE.md) for the current live-surface status.

## What it is

**Crosscheck** is the verification layer your analytics agent calls. An analyst agent
proposes a number with the SQL that produced it; a verifier agent must re-derive the same
number by a **different method**; if they disagree, an adjudicator rules on the artifacts
and the analyst retries — or the run escalates and publishes nothing. Accepted answers
ship with a sealed, re-runnable receipt.

One sentence to remember: **a number is published only when a second method re-derives
it — and anyone can try to forge the receipt.** In the live free-model run
(`run_31960e12fefa`, `model_mode: online`) the model wrote the plan and SQL, the protocol
corrected its claim to the artifact, and the verifier reproduced **$97,653.58** from 131
raw rows: accepted on attempt 1. In the offline-policy walkthrough and sample receipt, the
same protocol catches a join fan-out that misses by $18,069.05.

**The 20-second proof:** open `/verify` in the local or hosted deployment (or
`/verify?run=run_31960e12fefa` for the live run's receipt). The interactive
edit/re-seal/re-verify lab requires the running service — use the local quickstart if the
temporary hosted sandbox is unavailable; the static Pages replay only displays the
recorded live run/sample receipt and cannot run the API. With the current verifier and default settings, the sample
passes 26/26 checks; the live run's receipt passes 18/18. Click **Edit the answer (+$1)**
with re-seal on: the checksum recomputes, then `signature` and `answer` fail (24/26 on
the sample, 16/18 on the live receipt). Hosted receipts are Ed25519-signed; the public
key is `config/receipt-public-key.pem`. Restore returns to verified. The verifier is
stateless: `POST /api/verify` takes JSON and the dataset hash, not a stored run.

## The one thing to watch

In the offline policy demo, a join duplicates rows:

| | Analyst (SQL) | Verifier (row-level) |
| --- | ---: | ---: |
| Net revenue | $115,722.63 | $97,653.58 |
| Rows | 150 | 131 item rows |
| Orders with multiple refunds | - | 8 |

The adjudicator's ruling is generated from those artifacts, names the join as the culprit,
and the retry lands exactly on $97,653.58. The same rule catches an order count
(150 joined rows vs 55 orders) and an average order value ($771.48 vs $1,775.52).

**Scene two — unanimous agents can still be wrong:** Q3 completed midmarket revenue is
computed as $93,097.63 by both methods. A labelled synthetic ledger control total of
$91,500.00 disagrees, so the run escalates with **no receipt**. Scene three is the
`/verify` tamper lab. Expected outputs and commands: [`docs/SCENARIOS.md`](SCENARIOS.md).

## Run it (60 seconds)

```bash
docker compose up --build      # http://localhost:8000 (demo packs + ledger scene loaded)
# or
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev,signing]"
bash scripts/verify.sh         # lint, types, 1,288 tests, a real run + receipt, MCP
CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json \
CROSSCHECK_RECONCILIATION=config/reconciliation.example.json \
  .venv/bin/crosscheck serve --port 8000
```

No API key is needed for this path (the default offline policy). For model-backed runs,
set `CROSSCHECK_MODEL_BASE_URL` (the on-switch); `CROSSCHECK_MODEL` defaults to
`gpt-4o-mini` and `CROSSCHECK_MODEL_API_KEY` is optional/omitted if empty (most hosted
providers require one). Free tiers can rate-limit (HTTP 429), and the protocol checks are
provider-independent either way. The live console is at `/console`, the tamper lab is at
`/verify`;
[`docs/SCENARIOS.md`](SCENARIOS.md) gives the four scenes and expected outputs.
`docs/demo/` has the narrated demo, the 2:07 technical walkthrough, and captions for both.
For online-model evidence (44/44 selected receipts re-verified, including 21 child runs; receiptless escalations excluded),
see [`docs/MODEL_EVIDENCE.md`](MODEL_EVIDENCE.md).

## What else ships

- **Verification bundles + audit report**: `GET /api/runs/{id}/bundle` zips the receipt,
  sealed CSV snapshot, declared metric contract (when needed), a print-friendly
  `report.html` and a one-line verify README. `GET /api/runs/{id}/report` serves that
  report directly, and `crosscheck report <run_id> --out report.html` renders it offline
  (example screenshot: `docs/screenshots/audit-report.png`).
- **Instant console verification**: after `receipt.issued`, the console automatically
  calls `/api/runs/{id}/verify` and shows every PASS/FAIL check and `RECEIPT VERIFIED`
  next to the answer; the manual button shares the same path. Replaying `?run=<id>`
  keeps Verify, Copy JSON, Bundle, Report and auto-verify working.
- **Self-hosted API docs**: `/api/docs` renders `/api/openapi.json` with local assets,
  filterable by path/method; no external CDN, CSP-safe.
- **Question scope**: on the demo, `order count from 2026-03-12` returns 516 (3 on
  that day). `order count in Q3 ٢٠٢٥` and `order count for customers (with refunded
  orders)` escalate without receipts: no matching quarter and unsupported customer
  cohort, respectively. `What was average customer revenue in Q3 for enterprise
  customers?` also escalates. Ask for `average order value` for that scope to
  verify $1,775.52 per order. See `tests/test_e2e.py`.
- **Scope checks** (orders demo): `order count for status = cancelled` verifies
  39; `status != cancelled` escalates. `how many orders have refunds?` also
  escalates: refund rows and order status are different predicates. Try
  `net revenue for mid‑market customers` ($413,120.13). Quarter lists, open
  `to date` periods and `subscription revenue` on this pack issue no receipts.
- **Signed refusal records**: escalated runs publish no answer and no receipt, but
  `GET /api/runs/{id}/refusal` seals why, and `crosscheck verify refusal.json` checks it.
- **Runtime operator oracle**: nominate an uploaded ledger extract as the independent
  oracle at runtime (`POST /api/oracle` or the console), sealing `oracle_sha256` in new
  receipts; bundles include the oracle CSVs.
- **Self-serve controls** (disposable review sandbox): upload CSV/Parquet, define a
  metric contract, set a control total — all through the console or API.
- **External-oracle path, one command**: `python scripts/oracle_demo.py` runs a full
  `require_oracle=True` verification against the clearly labelled synthetic plumbing
  fixture and prints the sealed `assurance: independent-source`, oracle hash, check
  count and `RECEIPT VERIFIED`. Production deployments point `CROSSCHECK_ORACLE_DATASET`
  (or `CROSSCHECK_ORACLE_PG_DSN` / runtime `POST /api/oracle`) at their own extract.
- **Interfaces**: CLI, FastAPI + SSE console, Python SDK and MCP server
  (`ask_data`, `verify_receipt`, `list_datasets`).

## Rubric map

| Criterion (weight) | Where the evidence is |
| --- | --- |
| **Technical Architecture & Engineering Depth (35%)** | [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) (protocol, event sourcing, trust boundaries) · `src/crosscheck/protocol.py` (invariants) · `orchestrator.py` (budgets, retries, adjudication, resume) · `tools/sql.py` + `tools/recompute.py` (two real methods) · `agents/` (typed contracts, repair loop) · `docs/adr/` · 1,288 tests collected, ruff + mypy clean |
| **Innovation & Originality (25%)** | The cross-examination protocol: independent method enforced by the protocol, artifact-grounded adjudication, targeted retry, and a receipt that re-executes the *rejected* attempt too (`docs/adr/0001`, `0003`). See the README "How this differs" table. |
| **Real-World Utility & Scalability (25%)** | Five built-in metrics across two packs; validated CSV/Parquet uploads; declared metric contracts; external oracle/control totals; audit-receipt framing (explicitly not a compliance claim); dispute-to-training-data export (`training.py`); MCP server + Python SDK; measured performance in [`docs/BENCHMARK.md`](BENCHMARK.md) and [`docs/DUCKDB.md`](DUCKDB.md). |
| **Execution & Demo Clarity (15%)** | Landing page with backend-free replay, console, runs and tamper-lab pages, docs, an 80-second live-model film plus a 2:07 technical walkthrough (`docs/demo/`), a Docker one-liner, and [`docs/REPRODUCE.md`](REPRODUCE.md). |

## What is genuinely different

| Common pattern | What it actually does | Crosscheck |
| --- | --- | --- |
| Self-consistency | Samples the same model and votes | Requires a **different method**, enforced by the protocol |
| LLM-as-judge | A model gives an opinion on prose | The adjudicator rules on artifacts: row counts, hashes, two computed values |
| Agent debate | Agents chat until convergence | A typed state machine with invariants; convergence is not acceptance |
| Logging | You watch what happened | Acceptance is gated on independent reproduction, and the receipt is re-runnable |

## Honest limits

Try `python -m pytest -q tests/test_snapshot_integrity.py` with the dev dependencies.
Duplicating refund `R-0069` or dropping order `O-1257` while keeping its children
escalates with zero attempts and no receipt. Clean March 2026 enterprise net revenue
replays at **$27,983.67**. A valid key structure alone cannot establish source accuracy.

- The hero film and Pages replay use a real live run of a free model
  (`cheaperinference/beam-contributor`, `run_31960e12fefa`, `model_mode: online`; see
  [`docs/ONLINE_DEMO.md`](ONLINE_DEMO.md)). The 2:07 technical walkthrough was recorded
  under the deterministic offline policy and keeps its `OFFLINE POLICY - NO MODEL KEY`
  badge. The free-model provider can be rate-limited; `tests/test_llm_path.py` and
  `tests/test_online_http.py` exercise the model path without it.
- The independent method is **same-author** — structurally different (SQL engine vs a
  plain Python row walk), not independently sourced. Operator-supplied oracle/control
  totals can veto unanimous agreement; they are optional by default.
- Built-in packs cover warehouse metrics (net revenue, order count, AOV, refund rate)
  and SaaS MRR. Other schemas need declared metric contracts (see `data/tickets-demo`).
  **Warehouse backend trade-off:** a plain install includes DuckDB, and the CLI and API
  use it by default (a hash-keyed local cache file opened read-only); direct library
  callers constructing `Settings()` keep the SQLite default unless they enable/bind
  DuckDB themselves. Opt out with `--sqlite` or `CROSSCHECK_AUTO_DUCKDB=0`; automatic
  execution also falls back to in-memory SQLite if DuckDB cannot be imported. For
  50,000 orders, [`docs/DUCKDB.md`](DUCKDB.md) measured
  **3,128 ms / 338 MB peak RSS** (DuckDB) vs **31,131 ms / 457 MB** (SQLite) for one
  disputed run; run time varies with machine load. Production/warehouse PostgreSQL is
  the optional path via the `postgres` extra and `CROSSCHECK_POSTGRES_DSN`; it takes
  precedence over automatic DuckDB and does not replace the SQLite event store (see
  [`docs/POSTGRES.md`](POSTGRES.md)). Neither Snowflake nor BigQuery is supported.
- The hosted review URL is a temporary sandbox and may be cold, slow, or unavailable;
  `docker compose up --build` locally gives the interactive paths (console and `/verify`
  lab), and the static Pages replay shows the recorded live run/sample receipt. No uptime
  guarantee. The ledger control total in scene two is a labelled synthetic
  fixture, not a real customer GL, and the shipped demo datasets are synthetic. The
  hosted review deployment allows anonymous mutations only while
  `CROSSCHECK_ALLOW_LOCAL_DATASETS=1` is set and shows a disposable-sandbox banner;
  durable deployments should set `CROSSCHECK_API_TOKEN`.

## Questions

[`docs/FAQ.md`](FAQ.md) answers the ones judges usually ask — multi-agent or not, where the
model is, what is new, scale, security, trust in the numbers, business model — including
the uncomfortable ones.

## Where to look if you have one more minute

1. `src/crosscheck/protocol.py` — the invariants (short).
2. `tests/test_e2e.py` — the disputed run, crash-resume, and the receipt that proves the correction.
3. `docs/SCENARIOS.md` — the three live scenes with exact commands and outputs.
