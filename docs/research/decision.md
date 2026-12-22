# Decision record

Full idea list, adversarial filter and scoring: [`ideas.md`](./ideas.md).
Competitor analysis: [`competitors.md`](./competitors.md). Past winners: [`past-winners.md`](./past-winners.md).

## Decision

**Build: Crosscheck - proof-carrying answers from a multi-agent protocol.**

> Ask your data a question. Get an answer with a receipt. If the agents disagree,
> the disagreement is adjudicated before you ever see a number.

**Backup: Rewind** - an agent replay-and-fork debugger (idea 23). It stays the fallback
because it shares the event-sourced core and the trace UI, so switching costs little.

## Why this one

Weighted score 8.85 / 10 (see `ideas.md` section 4). The three reasons:

1. **It fits 35% architecture without trying.** The rubric asks for orchestration logic,
   tool-use reliability, state/memory, latency and code quality. Crosscheck's protocol
   layer *is* those things: typed messages, an event-sourced run log, sandboxed SQL,
   independent re-derivation, adjudication, retries and budget enforcement.
2. **The aha is visual and honest.** A red `DISPUTED` verdict flips to a green
   `ACCEPTED` one because a real join fan-out was caught by a genuinely different
   method. Nothing is staged: the two numbers are computed from the seed data.
3. **It generalises.** The protocol is domain-agnostic; the data-analysis swarm is the
   demo, not the ceiling. That is the "scalability" story in a sentence.

## Rejected, and why

- **Anti-agent, Autopsy, Flight recorder, Peer review, Double-entry memory, Eval foundry,
  Tool smith, Drift sentry, Continual memory, Schema drift guard** - kept in the long list
  but scored below 8.0: narrower utility, weaker 90-second demo, or too close to an
  existing product.
- **Handoff capsule, Budgeted debate** - killed in the adversarial pass: the strongest
  objection could not be answered in one sentence (no credible benchmark / low wow).
- **Deadlock breaker** - killed: cannot be shown convincingly in 90 seconds.
- **Anything requiring proprietary sponsor access** (Adaption Labs training credits) -
  cannot be built or demoed without an API key; the learning loop is instead documented
  and exported as Adaption-ready JSONL.

## Pre-mortem (what would make this lose) and the design response

| Risk | Response baked into the design |
| --- | --- |
| "Another AI data analyst" | The pitch and UI lead with the **protocol and the receipt**, not the chatbot. |
| "The disagreement is fake" | Real fan-out bug from the seed data; both methods execute for real; numbers are never hard-coded; the receipt can be re-verified. |
| "No real LLM" | Provider-agnostic model layer with a real OpenAI-compatible backend, plus an honest offline policy used only for reproducible demos/tests. |
| "Too complex for 90s" | One screen, three actors, red -> green. Everything else is below the cut line. |
| "Brittle" | Deterministic seed; unit tests per protocol transition; end-to-end disputed run in CI. |
| "URL dies with the sandbox" | Docker one-command run + a static replay of a real run that needs no backend. |
| "Doesn't use the sponsor" | Disputes become a provenance-carrying training set exported for Adaption-style continual learning. |

## Assumed constraints

- Deadline Dec 31, 2026; submit by Dec 30 to be timezone-safe.
- No GitHub token in this environment -> deliver a local repo + bundle, never a fake URL.
- No hosted model key -> the live demo must work without one.
