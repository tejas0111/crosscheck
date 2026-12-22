# FAQ

The questions a judge is most likely to ask, answered plainly - including the uncomfortable
ones.

## 1. Is this actually multi-agent, or one prompt with personas?

Four roles run as separate protocol steps, each with its own output contract and its own
method: the planner decomposes, the analyst writes and executes SQL, the verifier re-derives
the number with a structurally different algorithm, and the adjudicator rules on the
resulting artifacts. The protocol - not an LLM - decides who runs next and whether the
result is admissible. A single-prompt wrapper cannot produce a `DISPUTED` state with two
independently computed numbers.

## 2. Where is the AI model?

Behind a gateway (`src/crosscheck/llm/`). Any OpenAI-compatible endpoint can power the
agents via `CROSSCHECK_MODEL_BASE_URL`. In this sandbox no model key exists, so the recorded
demo uses a deterministic *policy* instead - labelled as such everywhere, never presented as
a model. The model path is implemented and tested end to end
(`tests/test_llm_path.py`), and `docs/adr/0004` explains the decision.

## 3. What is genuinely new?

Three things, together:
- **Independent method enforced by the protocol** - acceptance is impossible when the
  verifier repeats the analyst's method (an invariant, not a prompt).
- **Artifact-grounded adjudication** - the ruling compares row counts and hashes, and the
  numbers can never come from model prose.
- **A receipt that proves the correction** - verification re-executes the rejected attempt
  and the ruling, not just the final answer.

## 3b. What if I ask something it cannot verify?

It refuses. A question that names no metric the dataset supports, or asks for an analysis
the protocol does not do (grouping, ranking, a trend, a rate, a relative date like "last
year"), ends the run as `ESCALATED` with no answer and no receipt - it never falls back to
"assume they meant revenue". Example:

> "Which customer segment had the highest refund rate last year?" -> escalated, no answer.
> "What was net revenue in Q3 for enterprise customers?" -> verified.

## 4. How is this not self-consistency or an LLM judge?

Self-consistency samples the *same* method and votes; Crosscheck requires a *different*
method. An LLM judge gives an opinion on prose; the adjudicator rules on artifacts. See the
comparison table in the README.

## 5. Does it scale?

The web process is stateless per request and the stores are SQLite with short transactions;
runs are executed off-thread and streamed over SSE. Measured on this 4-vCPU sandbox: median
11 ms per full disputed run, and 8 concurrent runs finish in about 0.3 s
(`docs/BENCHMARK.md`). Real production scaling would move the database to Postgres and the
runs to a queue - the protocol and receipts do not change.

## 6. Who is the user?

Maya, a data analyst who has to defend a number in a Slack thread or a board deck, and
Priya, a platform engineer who owns internal agent tooling. See `docs/PRODUCT_SPEC.md`.

## 7. What about security?

Read-only in-memory SQL with a statement allowlist, row and time limits; schema-validated
agent output; per-run budgets; CSP and security headers; rate limits; an optional bearer
token; no filesystem tool for agents; no secret ever logged. `SECURITY.md` has the threat
model.

## 8. Can I trust the numbers in the demo?

Every number comes from the shipped seed data (`data/demo/`, generated with a fixed seed)
and a real run. `crosscheck verify receipt.json --dataset data/demo` re-executes both
methods and checks the hashes. Nothing in the README or the video is hand-entered.

## 9. What is the business model?

Honest answer: it is not validated. The wedge is the audit receipt for teams that must
defend AI-produced numbers, plus the verified-failure data flywheel for model teams. The
core is open source (Apache-2.0). There are no users, revenue or testimonials claimed.

## 10. What would you build next?

More tool pairs beyond SQL + recompute (HTTP vs fixtures, code vs differential tests), more
connectors, multi-user runs, and a trained adjudicator adapter from exported dispute data.
`README.md` has the roadmap.

## 11. Why should I believe the "independent" method is independent?

It is structurally independent: a different engine (SQLite joins vs a plain Python row
walk), a different algorithm (aggregate-then-join vs group-per-order), and no shared code
path. It is *not* organisationally independent - the same author wrote both - and that is
listed as a known limitation rather than hidden.
