# Product spec - Crosscheck

*Proof-carrying answers from a multi-agent protocol.*

## Problem

AI assistants are fluent and unauditable. Ask for a number and you get a confident answer
with no way to tell whether it was computed or guessed. Multi-agent systems make this worse:
more agents produce more confident wrong answers, and "the agents agreed" is not evidence when
they share the same blind spot. Teams cannot ship a number they cannot defend to a customer,
an auditor, or a board.

## User

**Primary - Maya, a data analyst** at a 200-person SaaS company. She is asked "what was net
revenue for enterprise in Q3?" and has to answer in a Slack thread. She can write SQL, but she
does not trust a single query to be right, and she cannot afford to show a wrong number.

**Secondary - Priya, a platform engineer** who owns internal agent tooling. She needs a
runtime where a model can be wrong without the *system* being wrong.

## The one-sentence value proposition

> Crosscheck only shows a number after a second agent re-derives it by a different method -
> and when the two disagree, a third adjudicates before anyone sees an answer.

## Core workflow (the demo)

1. **Load** the seed dataset (orders, items, refunds) - one click.
2. **Ask** "What was net revenue in Q3 for enterprise customers?"
3. **Plan** - the planner splits the question into a plan with success criteria.
4. **Propose** - the analyst writes a claim and an executable SQL query.
5. **Execute** - the SQL runs in a read-only sandbox; the result becomes a hashed artifact.
6. **Challenge** - the verifier re-derives the number with a *different method* (row-level
   recomputation, not SQL) and reports agreement or disagreement.
7. **Dispute** - on disagreement the verdict is `DISPUTED`; the adjudicator inspects both
   artifacts, names the culprit, and sends a targeted critique back.
8. **Retry / Accept** - the analyst revises; the loop repeats within a budget. If it cannot
   be resolved, the run `ESCALATES` to a human instead of guessing.
9. **Receipt** - the final answer ships with a hash-chained receipt that anyone can re-run.

## The aha moment

The number turns red, the two derivations are shown side by side ($482,910 vs $441,375), the
adjudicator says *"the refunds join fan-outs the item rows"*, and the retried answer comes back
green - with the reason and the receipt. In five seconds: **the system caught itself lying.**

## What makes it a new pattern (not a wrapper)

- **Claims carry executable evidence.** An agent output is not text; it is
  `{claim, method, query, artifact_hash}` and is rejected if the artifact does not exist.
- **Verification is independent by construction.** The verifier must use a different method
  than the proposer; the protocol refuses a verifier that repeats the same method.
- **Adjudication is grounded.** The adjudicator rules on artifacts and methods, not on prose.
- **The run is a protocol, not a chat.** Explicit states with invariants, budgets, and a
  terminal `ESCALATED` state that is a first-class outcome.

## Scope - v1

In: CSV/SQLite datasets, one question per run, planner/analyst/verifier/adjudicator roles,
sandboxed read-only SQL, independent recomputation, dispute/retry loop, event-sourced run
log with resume, receipt export and verification, live event stream, replay/fork from the UI,
single-user, deterministic seed, Docker.

**Cut line (out of scope for v1):** database connectors other than SQLite/CSV, auth and
multi-tenancy, natural-language follow-up chat, automatic chart building, model fine-tuning,
browser automation, mobile-native app, team collaboration, billing.

## Success criteria

- A fresh clone runs `docker compose up` and shows a disputed-then-accepted run in under 60s.
- `pytest` covers every protocol transition and one end-to-end disputed run.
- The receipt verifier re-executes the answer and fails loudly if the data or method changed.
- A judge can explain the product in one sentence after 90 seconds: *"It doesn't trust its
  own agents - it makes them prove it."*
