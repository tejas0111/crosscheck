# Challenge Brief - Zyrelyx Global AI Hackathon

> Compiled 2026-12-22 from the official Devpost pages. Every rule below is quoted or
> paraphrased from a primary source; source links are at the bottom. No dates, prizes
> or criteria are invented.

## 1. Event at a glance

| Field | Value (quoted/derived) |
| --- | --- |
| Event | Zyrelyx Global AI Hackathon |
| Platform | Devpost - <https://zyrelyx-global-ai-hackathon.devpost.com/> |
| Format | Online, asynchronous judging |
| Participants | ~1,250 shown on the participant nav (dynamic; 1,243 -> 1,250 between checks) |
| Deadline | **Dec 31, 2026 @ 7:15am PST / 10:15am EST** - Devpost prints the deadline in the viewer's timezone ("Dec 31, 2026 @ 7:15am PST" and "10:15am EST" both observed) |
| Judging | January 1 - January 8, 2027 |
| Winners announced | January 9, 2027 |
| Theme | "the AI agents era ... autonomous agents, multi-agent orchestration, tool-augmented reasoning, and production-ready AI systems" |
| Organizer contact | zyrelyx@gmail.com |

## 2. Judging criteria and weights

Quoted from the overview page:

| Criterion | Weight | Official description (quoted) |
| --- | --- | --- |
| Technical Architecture & Engineering Depth | **35%** | "Evaluates the underlying system design, multi-agent orchestration logic, tool-use reliability, state/memory management, latency optimization, and overall code quality. Judges look for production-grade engineering rather than thin API wrappers." |
| Innovation & Originality | **25%** | "Assesses the novelty of the problem-solving approach, creative application of autonomous AI workflows, and differentiation from existing market tools. Highlights projects introducing genuinely new agentic patterns or technical capabilities." |
| Real-World Utility & Scalability | **25%** | "Measures practical business or developer impact, commercial viability, security/guardrail readiness, and how effectively the solution can scale to real-world production workloads and enterprise users." |
| Execution & Demo Clarity | **15%** | "Evaluates the completeness of the working prototype, user experience, documentation clarity, and the quality of the live deployment and technical walkthrough video demonstrating end-to-end agent execution." |

**Ambiguity:** the overview renders "Real-World Utility & Scalability (25%)" twice. The four
criteria then sum to 110%, which is impossible. **Assumption:** it is a duplicate rendering
and the intended weights are 35 / 25 / 25 / 15 = 100%. We optimize for that.

## 3. Required or sponsor technologies

- The rules impose **no required SDK or sponsor technology**. The theme asks for
  "autonomous agents, multi-agent orchestration, tool-augmented reasoning".
- The prize descriptions mention **Adaption Labs AI Infrastructure** credits
  ("for synthetic data & custom model deployment"). This is a *prize*, not a stated
  requirement. **Assumption:** using it is optional; no Adaption Labs API key is available
  to us, so we design the model layer to be provider-agnostic and document how Adaption
  Labs could plug in.
- Suggested (not required) stack from the Resources page: "Next.js, React, TypeScript,
  Tailwind CSS, Python, FastAPI, LangGraph, Node.js, and REST/GraphQL/MCP integrations";
  "PostgreSQL (including pgvector), SQLite, Redis, Supabase, or object storage";
  deployment on "Vercel, Railway, Render, Fly.io, AWS, GCP, or Hugging Face Spaces".

## 4. Eligibility, teams, deadline, submission format

From the Rules page (quoted):

- "Participants may enter individually or in teams of up to **4 members**. Each participant may join only one team and contribute to one submitted entry, and all team members must be listed on the Devpost submission before the deadline."
- "All core application code, agent/orchestration logic, prompts, and creative assets must be built during the active submission window ending **December 31, 2026**. Existing open-source libraries, frameworks, public APIs, pre-trained foundation models, and starter templates are allowed, provided all third-party components and external code are clearly credited and disclosed."
- "Participants retain full ownership and intellectual property rights..."
- "Plagiarism, submitting pre-existing commercial products as new builds, fabricating benchmarks/metrics or demo results, tampering with submissions, or harassment will result in immediate disqualification."
- "Incomplete submissions or entries missing required links, repositories, or media after the deadline may be disqualified, and all judging scores and final award decisions are final."

**Eligibility ambiguity:** a participant's forum post (2026-12-20, topic 46262) states the
overview lists "Eligibility: Students only", while the rules page does not mention student
status; no organizer reply was visible. **Assumption:** open eligibility (rules are the
authoritative document), but this is a risk to confirm with the organizer before submitting.

## 5. Required deliverables

Quoted from the overview:

1. **Working Build & Live Deployment** - "A functional AI agent, multi-agent orchestration system, or autonomous application deployed to a live or inspectable environment, not just slide decks, static mockups, or basic prompt wrappers."
2. **Source Code / Repository Access** - "Clean, modular source code or technical architecture documentation so judges can inspect how models, tools, APIs, and state/memory layers are wired together."
3. **Technical Walkthrough Video** - "A focused demo video showing the system running end-to-end, handling inputs/tools, and demonstrating real workflow execution."
4. **Architecture & Setup Summary** - "A concise write-up explaining the system design, model/tool integrations, error/edge-case handling, and how to test or run the project."

From the Resources page: repo must be **public** and include a working README; the video on
YouTube/Vimeo must be **Public or Unlisted**; "double-check environment variables"; test the
live link in incognito.

## 6. Prizes

| Place | Cash | Extras (quoted) |
| --- | --- | --- |
| 1st - Grand Laureate of Autonomous Systems | $7,000 | Adaption Labs credits up to $7,000 ($1,750/member x4); global media feature; certificate |
| 2nd - Distinguished Systems Architect Award | $5,000 | Adaption Labs credits up to $5,000; ecosystem spotlight; certificate |
| 3rd - Frontier Innovation Award | $3,000 | Adaption Labs credits up to $3,000; ecosystem spotlight; certificate |

Total published prize pool: **$15,000**. "The cash value represents the amount used to
procure the credits" for the Adaption portion - i.e. credits are part of the headline value.
There are no separate "special" prize categories published. The three named awards are the
only categories, so the whole submission competes for one global ranking.

## 7. What the rubric implies about the winning entry

Weighted analysis (see `docs/research/decision.md` for the full reasoning):

- The largest weight is architecture depth, not UI polish. The winning entry must show a
  real orchestration engine: routing, state, retries, tool sandboxing and traces.
- Innovation is judged against "existing market tools", so a wrapper around a popular
  framework is weak; a new agentic *pattern* is strong.
- Utility needs a named user and a measurable workflow, plus guardrails/security.
- Only 15% is demo clarity, but a judge cannot award the other 85% if they cannot see the
  system run, so the demo gates everything else.

## 7b. Judges (from the overview page)

Carmen Ragg (Associate Partner, McKinsey & Company), Sai Santhosh (AI Product Manager and
Researcher), Kobi Tioro (AI Product Leader), plus a Zyrelyx judge. The panel is business and
product heavy, so the submission must make the value legible without protocol jargon, while
the repository still satisfies the engineering weight (35%).

## 8. Ambiguities and the assumptions chosen

| # | Ambiguity | Assumption used | Risk |
| --- | --- | --- | --- |
| 1 | Student-only eligibility claimed in the forum vs. absent from rules | Open eligibility | Medium - confirm with organizer |
| 2 | Duplicate 25% criterion (sums to 110%) | 35/25/25/15 | Low |
| 3 | Video length: Resources says "2-4 minute target"; task asks 60-90s | Produce a 90s hero cut **and** a 3-minute technical walkthrough | Low |
| 4 | "Live deployment" with no hosting credentials in this environment | Run locally via Docker + publish a reviewable URL from this sandbox; document external deploy | Medium - a URL that dies when the sandbox stops |
| 5 | Repo must be public but no GitHub token is available here | Local git repo + `git bundle` ready to push; do not fake a URL | Medium |
| 6 | Adaption Labs credits but no API access | Provider-agnostic model layer with an Adaption adapter documented | Low |
| 7 | Deadline timezone | Submit by Dec 30, 2026 to be safe across timezones | Low |
| 8 | "Built during the window" - our build starts Dec 22 | Inside the Dec 1-31 window; all code is new | Low |
| 9 | No gallery yet, so competitor set unknown | Assume ~1,200 registrants, many multi-agent demos | Medium - differentiate hard |

## 9. Sources

- Overview: <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Rules: <https://zyrelyx-global-ai-hackathon.devpost.com/rules>
- Resources: <https://zyrelyx-global-ai-hackathon.devpost.com/resources>
- Updates: <https://zyrelyx-global-ai-hackathon.devpost.com/updates>
- Project gallery (not yet published as of 2026-12-22): <https://zyrelyx-global-ai-hackathon.devpost.com/project-gallery>
- Discussions: <https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics>
- Eligibility question: <https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics/46262-eligibility-question-independent-builder-not-a-student>
- FAQ URL: 404 - "Sorry, that page does not exist." (no FAQ exists)

> Access note: the Devpost host is behind Cloudflare and returns 403 to plain fetchers; pages
> were read through the r.jina.ai reader. Quotes are verbatim from the rendered text.
