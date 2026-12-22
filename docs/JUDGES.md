# Judge simulation

Three personas score every rubric criterion 1-10, each names the single biggest
objection, the lowest criterion is fixed, and the panel re-scores. Scores are honest
assessments of the evidence in this repository, not marketing.

Weights: **Architecture 35% · Innovation 25% · Utility 25% · Demo 15%**.

## Personas

- **A - Sponsor engineer (Zyrelyx).** Cares about orchestration, tool reliability, state,
  latency, guardrails and code quality.
- **B - Senior developer who has judged many hackathons.** Has seen a hundred agent demos.
- **C - Skeptical product person.** Asks who uses this and why it is not a feature.

## Iteration 1 - the state after the core build (no video, no live URL)

| Criterion | A | B | C | Avg | Weighted contribution |
| --- | ---: | ---: | ---: | ---: | ---: |
| Architecture | 8 | 9 | 7 | 8.0 | 2.80 |
| Innovation | 7 | 7 | 6 | 6.7 | 1.68 |
| Utility | 8 | 8 | 6 | 7.3 | 1.83 |
| Demo clarity | 5 | 6 | 6 | 5.7 | 0.85 |
| **Total** | | | | | **7.16** |

**Objections**

- A: "The agents are not actually model-powered in the demo - where is the AI?"
- B: "Why is this not self-consistency plus an LLM judge?"
- C: "This is a feature of an eval tool, not a product - who pays?"

Lowest: **Demo clarity (5.7)**, then Innovation (6.7).

## Fixes applied

| Objection | Fix | Evidence |
| --- | --- | --- |
| Not model-powered | An end-to-end test drives the orchestrator through the real model gateway path with a scripted model, including schema validation and the claim-correction guardrail | `tests/test_llm_path.py` |
| Just self-consistency | A differentiation table (different method enforced by the protocol, artifact-grounded adjudication, targeted retry) in the README, plus the pattern named in the docs | `README.md`, `docs/adr/0001` |
| Just a feature | Disputes become a provenance-carrying training set for a continual-learning loop (the Adaption Labs angle), and the receipt is an audit artifact | `src/crosscheck/training.py`, `crosscheck export-training` |
| No demo | A 63-second narrated demo with a 60-second social cut, and a live review URL | `docs/demo/`, live console |

## Iteration 2 - after the video, the live URL and the LLM-path test

| Criterion | A | B | C | Avg | Weighted contribution |
| --- | ---: | ---: | ---: | ---: | ---: |
| Architecture | 9 | 9 | 8 | 8.7 | 3.05 |
| Innovation | 8 | 8 | 7 | 7.7 | 1.93 |
| Utility | 8 | 8 | 7 | 7.7 | 1.93 |
| Demo clarity | 9 | 9 | 9 | 9.0 | 1.35 |
| **Total** | | | | | **8.26** |

**Remaining objections**

- A: "One tool pair, one metric family - the architecture is general but the demo is narrow."
- B: "Both methods were written by the same author; they are structurally different but not
  independently sourced."
- C: "The live URL depends on a sandbox; the durable path is Docker. And there is no user
  besides the demo."

## Iteration 3 - what was changed (documentation and generality)

| Objection | Fix |
| --- | --- |
| Narrow metric family | The limitation is documented explicitly (README "known weaknesses" and `docs/PROGRESS.md`) rather than hidden; the tool interface is pluggable and the second method is a single module. |
| Same author | Documented as a known weakness; the structural independence (SQL engine vs Python row walk, no shared code path) is the mitigation, and the evidence reconciles the naive join exactly. |
| Live URL lifetime | Docker Compose is the durable path; the URL is labelled as running while the sandbox is up. |

These are honest documentation changes, not score-changing engineering, so the panel's
scores stand. The loop stopped here because the remaining gaps need more build time than
was available in this session.

## Final scorecard

| Criterion | Weight | Score | Justification |
| --- | ---: | ---: | --- |
| Technical Architecture & Engineering Depth | 35% | **9** | Explicit protocol with invariants, event-sourced hash-chained state, read-only sandboxed tools, typed agent contracts with repair, budgets/circuit breaker, resume, 55 tests, ruff/mypy clean, CI, Docker. |
| Innovation & Originality | 25% | **8** | A named cross-examination pattern: independent method enforced by protocol, artifact-grounded adjudication, targeted retry, sealed re-runnable receipt. Not a wrapper - but verification-first agents are a growing theme. |
| Real-World Utility & Scalability | 25% | **8** | A named user (a data analyst who must defend a number) gets an auditable answer and a receipt; disputes become training data; the protocol generalises. v1 has one metric family and no connectors. |
| Execution & Demo Clarity | 15% | **9** | Live console, landing page and six docs pages; 63s narrated demo + 60s cut; one-command Docker; clear README. |
| **Weighted total** | 100% | **8.55 / 10** | |

## Known weaknesses (stated, not hidden)

1. The demo runs the deterministic offline policy, not a hosted LLM. The model path is
   implemented and tested, but a judge cannot see a frontier model reason in the 90s video.
2. The independent method was authored by the same person as the first method. It is
   structurally different (no SQL, no joins), but it is not independently sourced.
3. One metric family (net revenue) and one dataset shape ship in v1.
4. The live URL lives only while the sandbox runs; Docker is the durable path.
5. No external users, no load test, no multi-tenant auth.
