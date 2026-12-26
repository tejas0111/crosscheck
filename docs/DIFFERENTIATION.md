# Differentiation, at three levels

What is actually different from the field, and what is not. Each level cites evidence
in this repository or the research records in `docs/research/`.

## 1. Concept - it is a verification gate, not a consensus mechanism

Most "AI analytics" products produce an answer and then attach confidence; most
"multi-agent" systems let agents agree. Crosscheck's acceptance rule is a protocol
invariant: a number is shown only when a *different method* reproduces it, a
disagreement is adjudicated on artifacts, and an unresolved run publishes nothing
(`src/crosscheck/protocol.py`, `README.md` "Why this is not self-consistency").

The competitor scan (`docs/research/competitors-2026.md`, 19 products) found no
product in AI analytics, data quality or LLM evaluation that enforces an independent
second derivation of a *specific answer*, adjudicates disagreement, and issues a
re-runnable receipt. The closest cousins - data diff and dbt unit tests - operate on
datasets and pipelines, not per question.

## 2. Engineering - the protocol is enforced, and the evidence is measured

- Method identity comes from the artifact's shape, not the agent's prose.
- State is an append-only hash-chained log; receipts re-execute the accepted methods
  *and* the rejected attempt, and the chain is checkable from the CLI and the API.
- The claims are checked against a construction-known truth: the metric contract, a
  DuckDB cross-engine run, and a shadow-mode evaluation of the whole protocol
  (**400 runs, every dispute caught and resolved, 0 accepted wrong answers** -
  `docs/EVALUATION.md`).
- The rules themselves are fault-injected: the mutation catalogue removes each
  promised rule and the suite must fail (`scripts/mutate.py`, run sharded in CI).
- The SQL runs in a read-only sandbox (`src/crosscheck/tools/sql.py`) and datasets can
  be read from CSV, SQLite or DuckDB without an export step.

This is the level where the entry is strongest: the guarantees are enforced by the
state machine and verified by fault injection, not by prompt instructions.

## 3. Product - a receipt per answer, embeddable, with honest gaps

- The wedge is the per-answer receipt, exposed through an MCP server and a Python SDK
  as well as the CLI and API.
- Metrics are declarable (`MetricDefinition`), so a team can add one without editing
  the package.
- The business case is written down as a hypothesis with one ICP and no claimed
  traction (`submission/BUSINESS_CASE.md`).

Gaps a buyer will see immediately: no public repository or hosted video yet, no real
model on camera, only a read-only DuckDB pushdown path (no Postgres or streaming
Python recompute), single-tenant auth, and a live URL that lasts only while the
sandbox runs.

## Where it is *not* different

The natural-language-to-SQL surface, the trust language, run history/replay and the
multi-agent visuals are common. An LLM adjudicator is still a judge unless it is
grounded by deterministic checks - which is why the adjudicator here computes its own
numbers. The differentiation is the enforced second method and the receipt, not the
chat interface or the agent names.

## The honest summary

Strong at levels 1 and 2, partially at level 3. The panels' remaining objections -
a real model in the demo, semantic independence of the second method, and the
unpublished links - are exactly the gaps between level 2 and level 3.


## Update 2026-12-26 - the real Zyrelyx field

A fresh search of the Zyrelyx field found a crowded set of multi-agent orchestration
entries (RelayForge, AegisSwarm, VeriFlow, SARATHI, QuotaMesh, Sentinel) and direct
verification rivals (MintLens, a citation-verified compliance agent, Mailtrail). One
project, **AegisMesh**, even demonstrates the same SQL join fan-out on orders, items and
refunds. The edge is therefore not "we have a verify button":

- **Re-execution, not a badge:** the receipt re-executes both methods (including the
  rejected attempt) against the dataset hash; anyone can try to forge it at `/verify`.
- **Agreement is not truth:** scene two blocks publication even when both methods agree,
  because an operator-supplied ledger control disagrees. This answers the same-author
  blind-spot objection with a runnable demonstration.
- **The judge can touch all three in ten seconds each** (`docs/SCENARIOS.md`).

See [`docs/research/zyrelyx-rivals-2026.md`](research/zyrelyx-rivals-2026.md) and
[`docs/research/zyrelyx-rivals-deep.md`](research/zyrelyx-rivals-deep.md) for evidence
and access limits (Devpost gallery was Cloudflare-blocked; entries came from indexed
snippets and public repositories).
