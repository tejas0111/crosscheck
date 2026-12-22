# Idea generation and adversarial filter

Goal: an idea that **wins** this hackathon - judged 35% architecture / 25% innovation /
25% real-world utility / 15% demo clarity - not one that merely works.

Four generation methods were used, and every idea is labelled with the method that
produced it:
**C** = combination (sponsor capability x pain point), **I** = inversion,
**K** = constraint (90-second demo / one screen / zero setup), **A** = analogy from
another field. Pain-point seeds (**P**) come from the problem-mining notes.

## 1. Raw ideas (44)

### Method C - combination (sponsor capability x pain point)
1. C - *Continual memory*: an agent that folds production failures into a small adaptively-trained model overnight (Adaption-style continual learning).
2. C - *Eval foundry*: turn a one-line spec into a synthetic adversarial eval set, then run agents against it and track regressions.
3. C - *Dataset expander for agents*: grow 10 golden traces into a training-ready set with an evidence column per row.
4. C - *Crosscheck*: every number an agent reports is independently re-derived before it is shown; disagreement is adjudicated.
5. C - *Tool smith*: given an OpenAPI doc, the agent writes a tool, writes its tests, and only keeps it if the tests pass.
6. C - *Drift sentry*: watches an agent's outputs over time and raises when behaviour drifts from a frozen golden set.
7. C - *Self-distilling router*: routes easy work to a small local model, hard work to a frontier model, and learns the boundary from outcomes.

### Method I - inversion
8. I - *Autopsy*: instead of finding bugs, explains why an agent run failed (causal chain, not stack trace).
9. I - *Anti-agent*: given an agent, generates the smallest input that breaks it (adversarial test writer).
10. I - *Un-autocomplete*: removes code instead of writing it - deletes dead paths and proves tests still pass.
11. I - *Interviewer*: an agent that only asks questions until requirements are unambiguous, then emits a spec.
12. I - *Slow agent*: deliberately spends its budget verifying before it answers; "trust over speed" as an explicit trade.
13. I - *Offline agent*: works with no API, no cloud, fully local (privacy-first).
14. I - *Disprover*: for every claim in a document, tries to falsify it; only unfalsified claims survive.
15. I - *Agent that refuses*: a high-stakes assistant whose main feature is a well-explained refusal with the exact missing evidence.

### Method K - constraint
16. K - *Agent court*: one screen - claim, challenge, verdict, receipt; 90-second demo.
17. K - *Paste-a-URL audit*: zero setup; paste a deployed agent URL and get a black-box reliability report.
18. K - *One-file migration*: migrate one file, prove it with the existing test suite in 90 seconds.
19. K - *Commit review in one command*: `npx`-style zero-config review of the last commit with a verdict.
20. K - *Single-file runtime*: a tiny embeddable agent engine in one Python file, no dependencies.
21. K - *One-screen incident*: paste a stack trace, get a root cause and a repro test.

### Method A - analogy
22. A - *Flight recorder*: an append-only black box for agents - every decision, tool call and input hash, reconstructable after an incident.
23. A - *Game replay + fork*: rewind an agent run to any step, change one thing, re-run the branch, diff the outcomes.
24. A - *Double-entry memory*: every belief is a ledger entry with a debit (evidence for) and credit (evidence against); balances must reconcile.
25. A - *Air-traffic control*: a scheduler that gives agents vectoring, separation and collision avoidance for shared tools/resources.
26. A - *Peer review*: agents submit "papers" (claims) with a reproducibility package; reviewer agents accept/reject.
27. A - *Triage nurse*: classify incoming support/incidents by severity and route to the right specialist agent with a handoff note.
28. A - *Surgical time-out*: a mandatory pre-action checklist + human approval before any irreversible tool call.
29. A - *Git for memory*: versioned agent memory with branches, merges and blame.
30. A - *Tower of Babel*: a shared protocol so heterogeneous agents (different vendors) can hand off work with typed messages.
31. A - *Adding machine with a tape*: every computation prints an audit tape a human can read; the answer is the tape's last line.
32. A - *Chess clock*: agents share a time budget per task; the orchestrator allocates and enforces it.

### Method P - pain-point seeds
33. P - *Why-did-you-do-that*: one-click natural-language explanation of any agent action with cited trace lines.
34. P - *Cost runaway breaker*: hard budget + circuit breaker + kill switch for agent fleets.
35. P - *Injection firewall*: scans tool outputs for prompt injection before they reach the planner.
36. P - *Handoff loss*: a typed context capsule so the next agent doesn't lose what the last one learned.
37. P - *Schema drift guard*: detects a changed tool response shape and repairs the agent's parsing.
38. P - *Agent test harness*: deterministic replay of recorded model/tool responses so agent tests are not flaky.
39. P - *Ground-truth generator*: builds a labelled set from human corrections.
40. P - *Deadlock breaker*: detects two agents waiting on each other and resolves with a priority rule.
41. P - *"Said vs did" auditor*: compares an agent's claims with its actual tool calls and flags unverified claims.
42. P - *Swallowed error detector*: finds tool errors that agents silently ignored.
43. P - *Crash-safe runs*: event-sourced state so a killed process resumes exactly where it stopped.
44. P - *Budgeted debate*: multiple agents argue under a token budget, and the budget forces a decision.

## 2. Clusters

| Cluster | Ideas | Theme |
| --- | --- | --- |
| **Verification & trust** | 4, 14, 15, 24, 26, 31, 41 | can I believe the output? |
| **Replay & forensics** | 8, 22, 23, 33, 38, 42 | can I understand what happened? |
| **Reliability runtime** | 25, 28, 32, 34, 35, 36, 37, 40, 43, 44 | can it run unattended? |
| **Self-improvement** | 1, 2, 3, 6, 7, 39 | does it get better? |
| **Adversarial security** | 9, 17, 27, 35 | can it be broken? |
| **Developer ergonomics** | 10, 11, 19, 20, 21, 29, 30 | is it pleasant to use? |

The two clusters with the most rubric surface are **verification & trust** and
**reliability runtime** - they are where "multi-agent orchestration logic, tool-use
reliability, state/memory management" lives. The winning concept should sit at their
intersection and carry a real vertical use case.

## 3. Top 15 - adversarial filter

Each idea gets the strongest argument a skeptical judge who has seen 200 submissions
would make. An idea is killed if that objection cannot be answered in one sentence.

| # | Idea | Strongest objection | Answer (one sentence) | Verdict |
| --- | --- | --- | --- | --- |
| 1 | Crosscheck (4) | "Another AI data analyst; the multi-agent part is decoration." | The protocol is the product: the answer is only shown after an independent method re-derives it, and a genuine join fan-out is caught live - the UI is the proof, not a chat box. | **keep** |
| 2 | Replay + fork (23) | "That is LangSmith/Weave/Phoenix with a rewind button." | Forking with a changed tool response and diffing the two branches is a new debugging primitive that existing trace viewers do not offer. | **keep** |
| 3 | Autopsy (8) | "Causal explanation is just an LLM summarising a trace." | The causal chain is built from the event graph (who consumed which artifact), not from a summary prompt. | **keep** |
| 4 | Anti-agent (9) | "Automated red-teaming is a crowded field." | The output is the *minimal* failing input, shrunk by a delta-debugging loop, which is a concrete artifact a developer can act on. | keep |
| 5 | Double-entry memory (24) | "Cute metaphor, unclear product." | Every belief carries for/against evidence and a reconciliation check, so contradiction is detected instead of averaged away. | keep |
| 6 | Flight recorder (22) | "Just logging." | The record is tamper-evident (hash chain) and replayable offline, which is what an incident review actually needs. | keep |
| 7 | Eval foundry (2) | "Synthetic evals are distrusted because they are easy." | Each generated case carries a seed and a provenance row, and is validated against a held-out human set before it counts. | keep |
| 8 | Tool smith (5) | "Code generation is table stakes now." | The keep/kill rule is the differentiator: a tool is only registered if its generated tests pass in the sandbox. | keep |
| 9 | Continual memory (1) | "Training on the fly is a research demo, not a product." | Scope it to a frozen adapter refresh with an eval gate, and the demo shows the eval improving - not magic. | keep |
| 10 | Drift sentry (6) | "Nobody wants another dashboard." | It blocks a deploy, which is an action, not a dashboard. | keep |
| 11 | Handoff capsule (36) | "That is just a message format." | A typed capsule with explicit assumptions/lost-context fields measurably reduces re-work in a handoff benchmark. | weak - needs a benchmark I cannot run credibly |
| 12 | Deadlock breaker (40) | "Rare edge case; hard to demo." | - | **kill**: cannot be shown convincingly in 90 seconds |
| 13 | Schema drift guard (37) | "JSON schema validation already exists." | The repair loop (re-parse with a new schema and replay) goes further than validation. | keep |
| 14 | Peer review (26) | "Sounds like academic role-play." | The reproducibility package is executable, so a reviewer's verdict is a test result, not an opinion. | keep |
| 15 | Budgeted debate (44) | "Debate agents are a well-known pattern." | The budget forces termination and the transcript is scored by outcome, not by eloquence. | weak - the wow is low |

Survivors: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 13, 14.

## 4. Scoring the survivors

Scale 1-10. Weights from the brief: architecture 35%, innovation 25%, utility 25%,
demo 15%. The remaining rows are tie-breakers / pre-mortem inputs, not part of the
hackathon score.

| Idea | Arch .35 | Innov .25 | Util .25 | Demo .15 | **Weighted** | Novelty vs market | Sponsor depth | Feasibility | One-sentence memory |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Crosscheck (4)** | 9 | 8 | 9 | 10 | **8.85** | 7 | 7 | 8 | "It catches its own wrong answer before you see it." |
| Replay + fork (23) | 9 | 8 | 7 | 8 | 8.15 | 7 | 7 | 8 | "Rewind an agent run, change one step, diff the branch." |
| Autopsy (8) | 8 | 7 | 8 | 7 | 7.60 | 6 | 6 | 7 | "It explains why an agent failed." |
| Anti-agent (9) | 8 | 7 | 7 | 8 | 7.55 | 6 | 6 | 7 | "It finds the smallest input that breaks your agent." |
| Double-entry memory (24) | 8 | 8 | 6 | 7 | 7.45 | 8 | 6 | 6 | "Agent beliefs that must reconcile like a ledger." |
| Peer review (26) | 8 | 7 | 7 | 6 | 7.15 | 6 | 6 | 6 | "Agents publish claims with a reproducibility package." |
| Flight recorder (22) | 7 | 5 | 7 | 7 | 6.50 | 4 | 5 | 8 | "A tamper-evident black box for agents." |
| Eval foundry (2) | 7 | 6 | 8 | 5 | 6.75 | 5 | 7 | 7 | "Turn a spec into adversarial evals." |
| Tool smith (5) | 7 | 6 | 6 | 7 | 6.50 | 5 | 6 | 6 | "It writes a tool and keeps it only if its tests pass." |
| Continual memory (1) | 6 | 7 | 6 | 5 | 6.05 | 6 | 9 | 4 | "The agent gets better with an eval gate." |
| Drift sentry (6) | 6 | 5 | 7 | 4 | 5.70 | 4 | 6 | 7 | "Blocks the deploy when the agent drifts." |
| Schema drift guard (37) | 6 | 5 | 6 | 5 | 5.60 | 4 | 4 | 8 | "Repairs an agent when a tool response changes shape." |

**Winner: Crosscheck (8.85).** **Backup: Replay + fork (8.15).**

## 5. Why the winner beat the backup

- Crosscheck's aha fits in 5 seconds of screen: a red **DISPUTED** verdict flips to a green
  **ACCEPTED** one with a receipt. Replay's aha needs a viewer to understand two timelines
  before the payoff.
- Crosscheck exercises the rubric's architecture criteria end to end - routing, typed
  outputs, sandboxed tools, state, retries, guardrails, latency - inside a product a
  non-technical judge understands ("I can trust the number").
- Replay is a developer tool: narrower utility, and it overlaps more with existing
  observability products.
- Crosscheck's protocol is reusable: the same engine can run a contract-checking swarm
  or an incident swarm, which makes the "scalability" story credible.
- The backup stays documented as the fallback if the primary build hits a blocker.

## 6. Pre-mortem - the 7 most likely reasons Crosscheck loses

| # | Failure mode | Design change that addresses it |
| --- | --- | --- |
| 1 | "Just another AI data analyst." | Lead the pitch, README and UI with the **protocol** ("proof-carrying answers"), and make the dispute + receipt the hero screen, not the chat. |
| 2 | "The disagreement is staged." | Use a real classic bug (join fan-out) that arises from the data itself, show the two real SQL/method outputs and row counts, and let anyone re-run it from the seed. Never hard-code the wrong number. |
| 3 | "No real LLM in the demo." | Provider-agnostic model layer; run a genuine local model when the box has one; otherwise label the policy honestly and show the same protocol driving it. |
| 4 | "Too complex for 90 seconds." | One screen, three actors, red -> green. Everything else is below the cut line. |
| 5 | "It is brittle / untested." | Deterministic seed, unit tests for every protocol transition, an end-to-end test of the disputed run, CI. |
| 6 | "The live URL dies with the sandbox." | Docker one-command run, plus a self-contained static replay of a real run that needs no backend. |
| 7 | "Doesn't use the sponsor." | Document and implement an Adaption-style learning loop: disputes become a training set exported as JSONL with provenance - the "continual improvement" story the credits are for. |

## 7. Anti-goals

- No chatbot in the hero position.
- No fabricated metrics, users, testimonials or benchmark numbers.
- No feature that does not serve a moment in the demo.
- No "agent swarm" theatre without a verifiable artifact per claim.
