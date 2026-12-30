# FAQ

The questions a judge is most likely to ask, answered plainly — including the
uncomfortable ones.

## Why did “orders with refunds” escalate?

`Refunded orders` selects an order status (63 demo orders). A refund row exists
for 103 orders, including 38 completed and two cancelled orders. The orders pack
cannot filter on that relationship or on customers' other orders. Refund rate is
refunded dollars divided by gross sales, not the share of orders with refunds.

Use one equality per dimension and one period for a scalar answer. Inequalities,
quarter lists, `as of`, `to date`, item-level questions and subscription revenue
on order data escalate without a receipt. Replay checks the parsed question and
calculation; it does not independently establish what a speaker meant.

## Which errors did Crosscheck catch?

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

## Can both methods agree on bad data?

Yes. For example, both could subtract the same refund twice. Crosscheck checks
known keys before execution and again during receipt replay. If a run escalates
for snapshot integrity, inspect the example IDs in `run.escalated`, correct the
source and start a new run. Multiple refunds per order are fine when their refund
IDs differ. A wrong amount or an entirely missing order and all its children can
still pass; use an independent control total to catch those differences.

## Does “verified” mean finance approved the definition?

**Check the definition before using the number.** On the synthetic Q3 enterprise data,
`revenue:booked-all-statuses-v1` sums item quantity × unit price minus refunds across
all statuses: **$97,653.58**. Ask “What was net revenue in Q3 for completed enterprise
customers?” for **$89,558.33**. The $8,095.25 difference comes from three cancelled
and five refunded orders. Both methods share a definition and snapshot; neither can
decide which KPI finance intended or detect every missing row. These examples have
`same-snapshot` assurance, no independent ledger check.

The 47 completed orders contribute $89,558.33; cancelled orders add $3,135.00 and
refunded orders add $4,960.25 after subtracting refunds. Choose the status in the
question. For a custom table, declare the SQL, filters and independent aggregation
in a [metric contract](../config/metrics.example.json) and load it via
`CROSSCHECK_METRIC_CONTRACTS`. That specifies meaning, not independent truth. Supply
an approved control via `CROSSCHECK_RECONCILIATION` for the exact dataset hash,
metric and filters ([synthetic example](../config/reconciliation.example.json)).

## Can I share proof without sharing the data?

**Bundles contain raw data.** The ZIP includes the entire pinned snapshot, including
customer IDs in `orders.csv`, even for a filtered question. Share only with authorized
auditors, not publicly. For review without CSVs, send `GET /api/runs/{id}/receipt`
JSON after checking the question, SQL and results for sensitive details. A trusted
public key can authenticate a signed receipt; replay needs the matching data.

The recipient can use a separately authorized copy of the snapshot and, for declared
metrics, the matching contract. `crosscheck verify` is a data replay, not a standalone
signature-only command.

**Walkthrough clarification (1:10–1:24).** Portable `verify` reruns rejected and
accepted calculations, checks ruling counts and nonempty critiques, and verifies the
hosted signature. It does not judge the reasoning or replay the event chain. The ZIP
contains an event digest, not the log. Add `--db path/to/run.db` with the original
run database to check the chain, event digest, stored receipt hash, model mode and
tolerance against the log.

## 1. Is this actually multi-agent, or one prompt with personas?

Four roles run as separate protocol steps, each with its own output contract and its own
method: the planner decomposes, the analyst writes and executes SQL, the verifier
re-derives the number with a structurally different algorithm, and the adjudicator rules
on the resulting artifacts. The protocol — not an LLM — decides who runs next and whether
the result is admissible. A single-prompt wrapper cannot produce a `DISPUTED` state with
two independently computed numbers.

## 2. Where is the AI model?

Behind a gateway (`src/crosscheck/llm/`). Any OpenAI-compatible endpoint can power the
agents: `CROSSCHECK_MODEL_BASE_URL` is the only variable required to switch the gateway
on. `CROSSCHECK_MODEL` is optional and defaults to `gpt-4o-mini`;
`CROSSCHECK_MODEL_API_KEY` is optional too (if empty, no `Authorization` header is sent;
most hosted providers require a key, while keyless local OpenAI-compatible endpoints can
leave it empty). Free-tier quotas can be exhausted
(the originally configured OpenRouter free key returned HTTP 429, its daily free-model
limit, when the recorded run was made, so that run used another free provider); free-tier
availability is not guaranteed, so bring your own free model/key if needed. The default
`CROSSCHECK_MODEL_FALLBACK=none` fails closed on a model error; `policy` opts into the
labelled `online-fallback` mode. The 80.0-second hero film and the Pages replay come from
a real live run of a free model (`cheaperinference/beam-contributor` via FreeAI),
`run_31960e12fefa`, `model_mode: online` — four model calls, verified receipt. A
deterministic *policy* is the default when no endpoint is configured and is used by the
technical walkthrough, labelled as such everywhere. The deterministic protocol checks
(independent method, challenge copies, receipt verification/signature) are
provider-independent and need no key. See [`docs/ONLINE_DEMO.md`](ONLINE_DEMO.md),
[`docs/MODEL_EVIDENCE.md`](MODEL_EVIDENCE.md) and [`docs/STATE.md`](STATE.md) for the live
status ledger.

## 2a. What can I evaluate with zero keys, and what if the live URL is slow or down?

Everything needed to judge the protocol works without a provider:
`docker compose up --build` (or the local quickstart), the console, the `/verify` tamper
lab, and `bash scripts/verify.sh`. The default offline policy needs no model key; the
provider-independent checks produce the same verdicts with or without an online model.
`python scripts/online_demo.py` is a scripted loopback HTTP simulation that needs no
provider account or key (it is not a real LLM), and `python scripts/oracle_demo.py` runs
the external-oracle flow against a clearly labelled synthetic fixture.

The hosted review URL is a temporary sandbox, not an uptime-backed service: it can be
cold, slow, or unavailable during judging. If it does not respond, use the one-command
local quickstart for the interactive console and `/verify` tamper lab (or the static
GitHub Pages replay, which needs no backend but only displays the recorded live run and
sample receipt — it cannot run the API or edit/re-seal/re-verify). No uptime is claimed.
Current live-surface status is recorded in [`docs/STATE.md`](STATE.md).

## 3. What is genuinely new?

Three things, together:
- **Independent method enforced by the protocol** — acceptance is impossible when the
  verifier repeats the analyst's method (an invariant, not a prompt).
- **Artifact-grounded adjudication** — the ruling compares row counts and hashes, and the
  numbers can never come from model prose.
- **A receipt that proves the correction** — verification re-executes rejected and
  accepted steps, checks that a dispute has a ruling with a critique, and hosted
  receipts are Ed25519-signed so attempts/provenance cannot be edited and re-sealed.

## 3a. How do I try to break it in 20 seconds?

Open `/verify`. It loads a real signed receipt and verifies it statelessly (26 checks,
signature included). Edit the answer, step value or question; the tamper lab recomputes
the seal (a public checksum, not a secret) and re-verifies. The seal passes, then
re-execution fails the forged step or answer and names the failing check. Restore returns
to verified. The same page accepts `/verify?run=<id>` from the runs table.

## 3b. What if I ask something it cannot verify?

For example, “order count for customers who had refunded orders” requires identifying
customers first, so it escalates. Ask for “order count for refunded orders” to count
only those orders. Parentheses or dashes around “with refunded orders” still describe
a cohort. For dates, `on 2026-03-12` means one day; `from 2026-03-12` means
that day and all later dates in the snapshot.

For Q3 enterprise customers, the demo has $97,653.58 in net revenue across 55 orders
from 43 purchasing customers. “Average order value” divides by 55 ($1,775.52).
“Average customer revenue” needs a different denominator and escalates.

A question that names no metric the dataset supports, or asks for an analysis
the protocol does not do (a forecast or an unsupported grouping), ends the run as
`ESCALATED` with no answer and no receipt — it never falls back to "assume they meant
revenue". Questions grouped by segment, region or status, by month in a named year, or
ranking highest/lowest segment/region are answered as one verified run per part, with
relative dates resolved from the dataset's latest date and a sealed `ranking.computed`
event for rankings. A monthly trend in a named year produces `series.computed` only when
all 12 months are accepted. Period comparisons (Q2 to Q3) and entity comparisons
(enterprise vs SMB) produce `comparison.computed` only when both parts are accepted.

> "Which segment had the highest refund rate in Q3?" → verified ranking on the demo warehouse.
>
> "What was customer satisfaction in Q3?" → escalated on the tickets demo, no answer.

## 4. How is this not self-consistency or an LLM judge?

Self-consistency samples the *same* method and votes; Crosscheck requires a *different*
method. An LLM judge gives an opinion on prose; the adjudicator rules on artifacts. See
the comparison table in the README.

## 5. Does it scale?

The service uses SQLite for run and event storage, a bounded worker pool for runs and SSE
for updates. The offline HTTP test measured a 622 ms median from POST to terminal status
at concurrency 5 ([`docs/LOADTEST.md`](LOADTEST.md)). [`docs/BENCHMARK.md`](BENCHMARK.md)
measures in-process work without HTTP or dataset generation: **11 ms median** per metric
(10/10 verified, offline policy) and **42.1 runs/s** for 8 parallel runs (0.19 s wall).
Those are small-dataset protocol numbers, not the 50k-order warehouse numbers.

**Warehouse backend default vs fallback:** a plain install includes DuckDB, and the CLI
and API use it by default (a hash-keyed cache file under the data dir, opened read-only).
Direct library callers constructing `Settings()` default to SQLite unless they enable and
bind DuckDB themselves (for example via `ensure_duckdb(dataset)`). For 50,000 orders,
[`docs/DUCKDB.md`](DUCKDB.md) measured **3,128 ms / 338 MB peak RSS** for DuckDB vs
**31,131 ms / 457 MB** for in-memory SQLite on one disputed run. Opt out with `--sqlite`
or `CROSSCHECK_AUTO_DUCKDB=0`; if DuckDB cannot be imported, execution falls back to
SQLite transparently. The production/warehouse path is PostgreSQL via the `postgres` extra
and `CROSSCHECK_POSTGRES_DSN`; it takes precedence over automatic DuckDB and does not
replace the SQLite event store. A separate run in [`docs/POSTGRES.md`](POSTGRES.md)
measured SQLite 18,400 ms / 478 MB, PostgreSQL 17,467 ms / 264 MB, and DuckDB
2,175 ms / 304 MB; run time varies with machine load, so compare within a table. For
more, see [`docs/SCALE.md`](SCALE.md).

## 6. Who is the user?

Maya, a data analyst who has to defend a number in a Slack thread or a board deck, and
Priya, a platform engineer who owns internal agent tooling. See the README for the working
workflow, and Q9 below for the unvalidated business case.

## 7. What about security?

Read-only SQL with a statement allowlist, row and time limits; schema-validated agent
output; per-run budgets; CSP and security headers; rate limits; and optional bearer auth.
`CROSSCHECK_TOKENS` accepts `label:role:token` entries for `admin`, `analyst` and
`reader`. `GET /api/whoami` reports the principal; `run.created` records the actor.
`CROSSCHECK_WORKSPACE` (or CLI `--workspace`) namespaces the SQLite file and state
directory per workspace for one configured process; this is storage isolation plus
optional token auth, not enterprise multi-tenant RBAC. The custom metric registry is
process-global, and seed/env-configured inputs remain shared. See
[`SECURITY.md`](../SECURITY.md) for the threat model.

## 8. Can I trust the numbers in the demo?

Every number comes from the shipped seed data (`data/demo/`, generated with a fixed seed)
and a real run. `crosscheck verify receipt.json --dataset data/demo` re-executes both
methods and checks the hashes. Nothing in the README or the video is hand-entered. The
datasets are synthetic and labelled as such; the scene-two reconciliation control total
($91,500.00) is also a labelled synthetic fixture, not a real customer ledger. Without an
operator-supplied oracle or control total, the two methods remain same-author (see Q10b
and Q11); external-truth assurance requires configuring that separate source.

## 9. What is the business model?

Honest answer: it is not validated. The wedge is the audit receipt for teams that must
defend AI-produced numbers, plus the verified-failure data flywheel for model teams. The
core is open source (Apache-2.0). There are no users, revenue or testimonials claimed.

## 10. What would you build next?

More tool pairs beyond SQL + recompute (HTTP vs fixtures, code vs differential tests),
more connectors, tenant isolation, and a trained adjudicator adapter from exported
dispute data. The README has the roadmap.

## 10b. Both methods could share the same wrong definition. What then?

Set `CROSSCHECK_RECONCILIATION` to your own reconciliation/GL totals, or add one at
runtime from the console's **Set control total** control / `POST /api/reconciliation/totals`
(the shipped demo fixture is synthetic and labelled), and even unanimous agreement is
blocked when the control disagrees. Scene two in [`docs/SCENARIOS.md`](SCENARIOS.md) shows
it: SQL and recompute both get $93,097.63 for Q3 completed midmarket revenue, the labelled
synthetic control total is $91,500.00, and the run escalates with no receipt. The control
total in the demo is a fixture, clearly labelled — not a real ledger. Without an
operator-supplied control, the same-author limitation remains and is stated in README.

## 11. Why should I believe the "independent" method is independent?

For the revenue demo, the analyst runs SQL and the verifier groups raw rows per order in
Python. On randomized challenge copies, DuckDB (the default for the CLI/API) or optional PostgreSQL can
compute both the query and a separately implemented reference value for built-in metrics.
Independence is about the method: the same author wrote both, and both can agree on a
wrong business definition. That is why an operator-supplied oracle / reconciliation
control can veto unanimous agreement (scene two), and why the limitation stays stated in
the README.
