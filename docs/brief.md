# Event brief — Zyrelyx Global AI Hackathon

**Checked 2026-12-30 UTC.** Direct event pages returned HTTP 403. This summary uses
indexed copies of the official overview, rules, schedule, resources and gallery,
plus the live [Devpost API](https://devpost.com/api/hackathons?search=zyrelyx) (event 32231).

- Overview: <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Schedule: <https://zyrelyx-global-ai-hackathon.devpost.com/details/dates>
- Rules: <https://zyrelyx-global-ai-hackathon.devpost.com/rules>
- Resources: <https://zyrelyx-global-ai-hackathon.devpost.com/resources>
- Updates: <https://zyrelyx-global-ai-hackathon.devpost.com/updates>
- Discussions: <https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics>
- Gallery: <https://zyrelyx-global-ai-hackathon.devpost.com/project-gallery>

Latest updates, discussion replies and extra [submission form](https://zyrelyx-global-ai-hackathon.devpost.com/challenges/start_a_submission)
requirements: **not verified — page returned 403/unavailable**. Recheck all three
when signed in; assume no extension or exemption.

## Deadline, format and tracks

- **Build and submission window (schedule):** Dec 1, 2026, 05:00 UTC through
  **Dec 31, 2026, 07:15 PST / 15:15 UTC**. Publish the complete Devpost entry before then.
- **Judging:** Jan 1–8, 2027; winners announced Jan 9, 2027.
- **Format:** online, asynchronous; solo or teams up to 4; one submission per
  participant.
- **Theme:** the AI agents era — autonomous agents, multi-agent orchestration,
  tool-augmented reasoning, and production-ready AI systems.
- **Tracks:** Devpost tags are Machine Learning/AI, Open Ended and Web. Separate
  tracks are not stated; assume one overall ranking.
- **Prizes (overview/API):** $14,375 advertised: Grand Laureate of Autonomous
  Systems $6,250; Distinguished Systems Architect $5,000; Frontier Innovation
  $3,125. Despite cash labels, the footnotes describe buying Adaption Labs
  infrastructure credits. Per-member amounts ($1,250/$1,000/$625) times four
  fall short of the listed totals. Assume credits only; confirm actual allocation.

## Sponsor technology

No mandatory SDK, model provider or sponsor integration is stated in the indexed
rules or requirements. Treat [Adaption Labs](https://docs.adaptionlabs.ai/) as
optional prize infrastructure. Crosscheck uses an [OpenAI-compatible gateway](ONLINE_DEMO.md);
no sponsor integration is claimed or apparent eligibility issue identified on that basis.

## Judging criteria (weights)

| Criterion | Weight | What judges look for |
| --- | ---: | --- |
| Technical Architecture & Engineering Depth | 35% | System design, multi-agent orchestration, tool-use reliability, state/memory, latency, production-grade code quality (not a thin wrapper). |
| Innovation & Originality | 25% | Novelty, creative autonomous workflows, genuine differentiation from existing tools. |
| Real-World Utility & Scalability | 25% | Practical impact, commercial viability, security/guardrail readiness, production scale. |
| Execution & Demo Clarity | 15% | Working prototype completeness, UX, documentation, live deployment and technical walkthrough. |

**Ambiguity logged:** the overview renders "Real-World Utility & Scalability (25%)"
twice, summing to **125%**. Assumption: count it once, 35/25/25/15 = 100%.

**Judges (overview):** Carmen Ragg, Sai Santhosh, Kobi Tioro and Amit Kala.
**Gallery and past winners:** gallery not accessible; indexed page says unpublished.
The API reports `winners_announced: false` for this edition. No prior-edition
winner list was verified; individual project pages do not establish awards.

## Required deliverables

Overview requirements, applying the stricter Resources checklist:

1. **Working build / live deployment** — functional agent, multi-agent system or
   autonomous application in a live or inspectable environment, beyond a mockup or prompt wrapper.
2. **Source code / repository** — overview allows modular source or architecture
   documentation; Resources calls for public GitHub/GitLab with a working README. Supply both.
3. **Technical walkthrough video** — show real end-to-end inputs, tools and execution.
   Resources specifies YouTube or Vimeo, Public or Unlisted, targeting 2–4 minutes.
4. **Architecture & setup summary** — README/docs explaining design, integrations,
   edge cases, and how to run/test.

## Disqualifiers and Crosscheck submission risks

**Immediate disqualification (Rules):** plagiarism, presenting an existing commercial
product as new, fabricated benchmarks, metrics or demo results, submission tampering
or harassment. Follow Devpost Community Guidelines. Keep synthetic data, replays,
offline policies and [online runs](MODEL_EVIDENCE.md) clearly distinguished.

**Incomplete entries or missing links, repositories or media after deadline may
be disqualified.** The [public repo](https://github.com/tejas0111/crosscheck) and
[temporary console](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console)
returned HTTP 200. Keep both accessible through judging and test signed out.
**Open blocker:** [STATE](STATE.md) records upload and submission as pending.
Upload the [2:07 walkthrough](demo/crosscheck-walkthrough.mp4), paste its share URL
and submit. A Pages MP4 alone fails [Devpost video URL validation](https://help.devpost.com/article/85-uploading-a-demo-video).

### Eligibility, teams and multiple entries

Apply the overview's **students only** restriction even though the indexed Rules
omit it. Entrants must be above the age of majority where they live; companies and
professional organizations are excluded. Standard geographic exceptions apply;
exact list **not verified — page returned 403/unavailable**. The entrant confirmed
student status; no organizer confirmation received. Check age and location for each member.
Rules allow solo or up to four total, all listed on Devpost before deadline.
Confirm each person joins only one team and contributes to only one entry;
the repository cannot establish roster or other submissions.

### Prior work, open source and licensing (Rules)

Core code, orchestration, prompts and creative assets must be built within the
window. The first commit (`2f1b39f`, Dec 22) is consistent with that requirement;
confirm provenance beyond Git. Existing open-source libraries, frameworks, public
APIs, pretrained foundation models and starter templates are allowed. Credit and
disclose **all third-party components and external code in both the repo and Devpost**.
Check [third-party notices](../THIRD_PARTY_NOTICES.md) against the final build and
include credits in the form. No specific source license is stated; Crosscheck uses
[Apache-2.0](../LICENSE). Entrants retain IP and grant Zyrelyx non-exclusive,
royalty-free showcase rights for project name, team details, summary and demo video.

### AI-use rules

Permission to use pretrained models does not settle AI-assisted coding. No specific
coding-assistant ban or disclosure format is stated in the indexed Rules; additional
conditions **not verified — page returned 403/unavailable**. AI agents assisted
Crosscheck development and review. Disclose tools and contributions in both places,
check generated work for third-party material and follow any form-specific instructions.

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
