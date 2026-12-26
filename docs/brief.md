# Event brief — Zyrelyx Global AI Hackathon

Compiled from the official Devpost pages (accessed 2026-12-22; event page URLs below).
This file is the one-screen index; `docs/challenge-brief.md` holds the quoted details and
assumptions, and `docs/research/` holds competitor and decision notes.

## Official sources

- Event overview: <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Rules: <https://zyrelyx-global-ai-hackathon.devpost.com/rules>
- Resources: <https://zyrelyx-global-ai-hackathon.devpost.com/resources>
- Updates: <https://zyrelyx-global-ai-hackathon.devpost.com/updates>
- Discussions: <https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics>
- Project gallery: <https://zyrelyx-global-ai-hackathon.devpost.com/project-gallery>
  (empty when last checked)
- Eligibility thread: <https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics/46262-eligibility-question-independent-builder-not-a-student>
- Deadline (from the Devpost page, shown in viewer timezone):
  **Dec 31, 2026, 7:15 am PST / 10:15 am EST**; judging Jan 1–8, 2027; winners Jan 9, 2027.
- No FAQ exists (404). Devpost is Cloudflare-protected; pages were read through the
  `r.jina.ai` reader, and quotes are verbatim from the rendered text.

## Judging criteria (official wording in `docs/challenge-brief.md` §2)

| Criterion | Weight |
| --- | ---: |
| Technical Architecture & Engineering Depth | 35% |
| Innovation & Originality | 25% |
| Real-World Utility & Scalability | 25% |
| Execution & Demo Clarity | 15% |

The overview renders "Real-World Utility & Scalability (25%)" twice (sums to 110%);
we assume the intended weights are 35/25/25/15. No sponsor SDK is required.

## Theme and prizes

Theme: "the AI agents era — autonomous agents, multi-agent orchestration, tool-augmented
reasoning, and production-ready AI systems". Prizes: 1st $7,000, 2nd $5,000, 3rd $3,000
(plus Adaption Labs credits); one global ranking, no separate track prizes.

## The bet

**When** a team asks an AI agent for a revenue or ops number and needs it to be defensible,
**they** can publish it only after a second agent re-derives it by a different method, have
disagreements adjudicated on artifacts before any answer is published, and hand an
auditor a re-runnable receipt that re-executes the rejected attempt and records the
adjudicator's ruling — **instead of** trusting a chat answer or a single SQL run —
**because** the protocol forbids publication without two artifact-bound derivations and
seals every accepted answer with challenge-copy derivation checks. Watch
`crosscheck verify` re-run the wrong query and the corrected one, check that a ruling with
a critique explains every rejected step, and print `RECEIPT VERIFIED`; or `crosscheck run`
refuse an unsupported question instead of guessing.

## Deadline plan (protected buffer)

- Dec 25–27: finish local hardening (auto DuckDB pushdown + benchmark, declarative derived
  metrics, CLI/console presentation, scripted online-path demo), verify clean install.
- Dec 28–29: final 3-model judge panel (xingchi/astra, iceman, beam), fix top flaws, freeze
  code; record/refresh demo film if time allows.
- Dec 30: user-only publication steps (public repo push, video upload, Devpost review and
  submit), with all links checked from a cold browser.
