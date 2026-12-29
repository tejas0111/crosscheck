# FAQ

The questions a judge is most likely to ask, answered plainly — including the
uncomfortable ones.

## 1. Is this actually multi-agent, or one prompt with personas?

Four roles run as separate protocol steps, each with its own output contract and its own
method: the planner decomposes, the analyst writes and executes SQL, the verifier
re-derives the number with a structurally different algorithm, and the adjudicator rules
on the resulting artifacts. The protocol — not an LLM — decides who runs next and whether
the result is admissible. A single-prompt wrapper cannot produce a `DISPUTED` state with
two independently computed numbers.

## 2. Where is the AI model?

Behind a gateway (`src/crosscheck/llm/`). Any OpenAI-compatible endpoint can power the
agents via `CROSSCHECK_MODEL_BASE_URL`, `CROSSCHECK_MODEL_API_KEY` and
`CROSSCHECK_MODEL`. The 80.0-second hero film and the Pages replay come from a real live
run of a free model (`cheaperinference/beam-contributor` via FreeAI),
`run_31960e12fefa`, `model_mode: online` — four model calls, verified receipt. A
deterministic *policy* remains available when no endpoint is configured and is used by
the technical walkthrough, labelled as such everywhere. See
[`docs/ONLINE_DEMO.md`](ONLINE_DEMO.md) and [`docs/MODEL_EVIDENCE.md`](MODEL_EVIDENCE.md).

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

Open `/verify`. It loads a real signed receipt and verifies it statelessly (25 checks,
signature included). Edit the answer, step value or question; the tamper lab recomputes
the seal (a public checksum, not a secret) and re-verifies. The seal passes, then
re-execution fails the forged step or answer and names the failing check. Restore returns
to verified. The same page accepts `/verify?run=<id>` from the runs table.

## 3b. What if I ask something it cannot verify?

It refuses. A question that names no metric the dataset supports, or asks for an analysis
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
measures in-process work without HTTP or dataset generation. For warehouse size and
memory, see [`docs/DUCKDB.md`](DUCKDB.md) and [`docs/SCALE.md`](SCALE.md). The optional
PostgreSQL connector runs analytics queries; it does not replace the SQLite event store.

## 6. Who is the user?

Maya, a data analyst who has to defend a number in a Slack thread or a board deck, and
Priya, a platform engineer who owns internal agent tooling. See the README for the working
workflow, and [`submission/BUSINESS_CASE.md`](../submission/BUSINESS_CASE.md) for the
unvalidated business case.

## 7. What about security?

Read-only SQL with a statement allowlist, row and time limits; schema-validated agent
output; per-run budgets; CSP and security headers; rate limits; and optional bearer auth.
`CROSSCHECK_TOKENS` accepts `label:role:token` entries for `admin`, `analyst` and
`reader`. `GET /api/whoami` reports the principal; `run.created` records the actor. Roles
share a workspace. See [`SECURITY.md`](../SECURITY.md) for the threat model.

## 8. Can I trust the numbers in the demo?

Every number comes from the shipped seed data (`data/demo/`, generated with a fixed seed)
and a real run. `crosscheck verify receipt.json --dataset data/demo` re-executes both
methods and checks the hashes. Nothing in the README or the video is hand-entered. The
datasets are synthetic and labelled as such.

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
Python. On randomized challenge copies, DuckDB (the default) or optional PostgreSQL can
compute both the query and a separately implemented reference value for built-in metrics.
Independence is about the method: the same author wrote both, and both can agree on a
wrong business definition. That is why an operator-supplied oracle / reconciliation
control can veto unanimous agreement (scene two), and why the limitation stays stated in
the README.
