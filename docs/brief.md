# Event brief — Zyrelyx Global AI Hackathon

Concise copy of the official rules and judging criteria used while building this
submission (checked 2026-12-30). Full event links:

- Overview: <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Rules: <https://zyrelyx-global-ai-hackathon.devpost.com/rules>
- Resources: <https://zyrelyx-global-ai-hackathon.devpost.com/resources>
- Updates: <https://zyrelyx-global-ai-hackathon.devpost.com/updates>
- Discussions: <https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics>
- Gallery: <https://zyrelyx-global-ai-hackathon.devpost.com/project-gallery>

## Deadline and format

- **Deadline:** Dec 31, 2026, 07:15 PST / 15:15 UTC.
- **Judging:** Jan 1–8, 2027; winners announced Jan 9, 2027.
- **Format:** online, asynchronous; solo or teams up to 4; one submission per
  participant.
- **Theme:** the AI agents era — autonomous agents, multi-agent orchestration,
  tool-augmented reasoning, and production-ready AI systems.
- **Prizes:** 1st $7,000, 2nd $5,000, 3rd $3,000 (plus Adaption Labs credits).
  No sponsor SDK is required by the rules.

## Judging criteria (weights)

| Criterion | Weight | What judges look for |
| --- | ---: | --- |
| Technical Architecture & Engineering Depth | 35% | System design, multi-agent orchestration, tool-use reliability, state/memory, latency, production-grade code quality (not a thin wrapper). |
| Innovation & Originality | 25% | Novelty, creative autonomous workflows, genuine differentiation from existing tools. |
| Real-World Utility & Scalability | 25% | Practical impact, commercial viability, security/guardrail readiness, production scale. |
| Execution & Demo Clarity | 15% | Working prototype completeness, UX, documentation, live deployment and technical walkthrough. |

**Ambiguity logged:** the overview renders "Real-World Utility & Scalability (25%)"
twice, summing to 110%. Assumption: the intended weights are 35/25/25/15 = 100%.

## Required deliverables

1. **Working build / live deployment** — functional multi-agent system, inspectable
   live, not a deck or prompt wrapper.
2. **Source code / repository** — public repo with clean modular source and architecture
   documentation.
3. **Technical walkthrough video** — YouTube or Vimeo, Public or Unlisted; the
   resources page targets 2–4 minutes.
4. **Architecture & setup summary** — README/docs explaining design, integrations,
   edge cases, and how to run/test.

## Eligibility assumption

The overview lists "Students only" and excludes companies/professional
organizations; the rules page is silent. The entrant confirmed student status; no
organizer reply was received. Assumption: eligible as a student entrant.

## How this submission answers it

- **Architecture (35%):** protocol state machine with enforced invariants, hash-chained
  event log, SQL sandbox vs independent Python row walk, signed re-runnable receipts
  — [`ARCHITECTURE.md`](ARCHITECTURE.md), `src/crosscheck/`.
- **Innovation (25%):** forced *different-method* re-derivation, artifact-grounded
  adjudication, receipt re-executes the rejected attempt — [`adr/0001-protocol-over-chat.md`](adr/0001-protocol-over-chat.md),
  [`adr/0006-receipts-prove-the-correction.md`](adr/0006-receipts-prove-the-correction.md).
- **Utility & scale (25%):** CLI, API/SSE console, Python SDK, MCP server; CSV,
  Parquet, SQLite, DuckDB and PostgreSQL; declared metric contracts; external
  oracle/control totals; [`BENCHMARK.md`](BENCHMARK.md), [`SCALE.md`](SCALE.md).
- **Execution & demo (15%):** [`JUDGE_PACK.md`](JUDGE_PACK.md), [`FAQ.md`](FAQ.md),
  [`SCENARIOS.md`](SCENARIOS.md), `docs/demo/` films and transcripts, Docker one-liner,
  and GitHub Pages replay site.
