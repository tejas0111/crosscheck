# 0001 - A protocol instead of a chat loop

- **Status:** accepted
- **Date:** 2026-12-22

## Context

Most multi-agent frameworks coordinate agents through free-form conversation: an LLM
picks the next speaker, and the loop ends when the text looks done. That is flexible but
unverifiable. There is no point at which the system can say "this claim is admissible",
and two agents repeating the same mistake look like consensus.

Verification workflows weight orchestration logic, tool-use reliability, state management
and guardrails at 35% of the score, and asks for genuinely new agentic patterns.

## Decision

Model a run as an explicit protocol: a finite state machine (`PROPOSING -> EXECUTING ->
CHALLENGING -> ACCEPTED | DISPUTED -> ADJUDICATING -> RETRYING | ESCALATED`) whose
transitions are checked against invariants over the run's facts.

The key invariant: a claim can only be accepted when a second artifact exists, produced by
a *different method*, with an agreeing value. Adjudication is a state with a typed ruling,
not a chat message.

## Consequences

- The system can refuse. `ESCALATED` is a first-class terminal state with no published
  answer.
- Every transition is testable without a model.
- The protocol is domain-agnostic; the data-analysis swarm is one instantiation.
- Slightly more ceremony than a chat loop: new capabilities have to be expressed as
  states/events rather than as another agent message.

## Alternatives considered

- **Free-form group chat with an LLM moderator** - rejected: no invariants, non-deterministic,
  hard to demo honestly.
- **Pipeline (plan -> execute -> verify) without adjudication** - rejected: it cannot
  explain a disagreement or retry with a targeted critique.
- **LangGraph graph** - a good general tool, but using it would outsource exactly the part
  the rubric asks us to demonstrate.
