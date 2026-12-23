# Judging signals - what the Zyrelyx panel will reward

> Research compiled 2026-12-23 for the Crosscheck submission to the Zyrelyx Global AI
> Hackathon. The official page was read through the `r.jina.ai` reader because the Devpost
> host blocks direct fetches; the challenge brief and repository docs were read locally.
> Claims about the people judging are **profile-based inference**, not inside knowledge -
> no public judging record for the three named judges was found. External claims carry
> their source URL; repository claims carry a file path.

## 0. Executive summary

1. **The rubric is architecture-heavy; the panel is business/product-heavy.** Weights are
   35% architecture, 25% innovation, 25% utility, 15% demo - but two of the three named
   judges are product people and one is a McKinsey Associate Partner. A technically deep
   submission that is not legible to them loses even though the rubric favours depth.
2. **Crosscheck's strongest axis is the one the rubric weighs most.** Protocol invariants,
   event-sourced state, artifact-bound claims, sandboxed tools, 406 tests, mutation
   testing and honest documentation are exactly "production-grade engineering rather than
   thin API wrappers" (the page's own phrase).
3. **Its weakest axis, read as a judge, is commercial evidence, not code.** There are no
   users, no pricing, no design partners and three competing value stories (audit
   receipt, training-data flywheel, MCP tool). The FAQ says so plainly
   (`docs/FAQ.md` #9). Utility is 25% - and 50% if the duplicated row on the page is real -
   and the 1st-prize description explicitly asks for "undisputed commercial viability".
4. **The recorded demo has no model in it.** It runs the deterministic offline policy
   (`README.md`, "Known limitations" #1). For an AI PM, an AI researcher and a sponsor
   engineer, this is the fastest way to lose the "is it really an AI agent?" argument,
   even though the model path is implemented and tested.
5. **The demo is 15% on paper but gates the other 85%.** Devpost's own guidance says the
   video is often the first - sometimes only - thing judges see. Today the video and the
   repository are still `[TO CONFIRM]` (`submission/SUBMISSION.md`), and the live URL dies
   with the sandbox.
6. **My honest band today is roughly 6.5-7.3/10 weighted**, consistent with the repo's own
   independent panel rounds (6.10-7.30, `docs/JUDGES.md`). Fixing the five items in
   section 6 plausibly moves it to ~7.8-8.4. Those are directional estimates, not
   measurements.

## 1. What the official page actually says

Everything below is quoted or paraphrased from
<https://zyrelyx-global-ai-hackathon.devpost.com/> (read via
<https://r.jina.ai/https://zyrelyx-global-ai-hackathon.devpost.com/>).

| Fact | What the page says | Why it matters |
| --- | --- | --- |
| Format | "Build & Submission Window (December 1 - December 31, 2026)", asynchronous judging Jan 1-8, winners Jan 9 | Judges review code, live deployment, traces and video without you in the room; the artifacts must speak for themselves. |
| Judging philosophy | "evaluated asynchronously by an independent panel of senior engineers, AI researchers, and technical leaders who scrutinize system architecture, fault tolerance, orchestration reliability, and real-world impact" | Architecture *and* real-world impact are named together. |
| Weights | Architecture 35%, Innovation 25%, Utility 25%, Utility 25% again, Demo 15% | The printed rows sum to 125% if the duplicate counts, 100% if it does not. Plan as if utility is 50%. |
| 1st prize | "absolute technical mastery, pristine architectural scalability, and **undisputed commercial viability**" | The organizer's own words put commercial viability in the top award. |
| 2nd prize | "exceptional agentic orchestration, resilient production reliability, and **high-impact real-world utility**" | Reinforces the utility weight. |
| 3rd prize | "standout technical execution, creative multi-agent design, and **compelling deployment readiness**" | Deployment readiness is explicitly rewarded. |
| Qualification | "not just slide decks, static mockups, or basic prompt wrappers"; requires working build, repo access, walkthrough video, architecture summary | A judge is instructed to reject wrappers and mockups. |
| Judges | Carmen Ragg (Associate Partner, McKinsey & Company), Sai Santhosh (AI Product Manager and Researcher), Kobi Tioro (AI Product Leader), plus a Zyrelyx entry ("Looking for judges") | The named panel skews business/product, with the organizer supplying technical depth. Devpost notes judges may change. |

The rubric's own words, used throughout section 4:

- **Technical Architecture & Engineering Depth (35%)** - "underlying system design,
  multi-agent orchestration logic, tool-use reliability, state/memory management, latency
  optimization, and overall code quality ... production-grade engineering rather than thin
  API wrappers."
- **Innovation & Originality (25%)** - "novelty of the problem-solving approach, creative
  application of autonomous AI workflows, and differentiation from existing market tools
  ... genuinely new agentic patterns or technical capabilities."
- **Real-World Utility & Scalability (25%)** - "practical business or developer impact,
  commercial viability, security/guardrail readiness, and how effectively the solution can
  scale to real-world production workloads and enterprise users."
- **Execution & Demo Clarity (15%)** - "completeness of the working prototype, user
  experience, documentation clarity, and the quality of the live deployment and technical
  walkthrough video demonstrating end-to-end agent execution."

## 2. The judge mix, one profile at a time

### 2.1 Carmen Ragg - Associate Partner, McKinsey & Company

**What the profile rewards.** McKinsey's own material on hackathons and innovation
competitions points at the same four things:

- **Customer-anchored output.** A good hackathon is "centered on the customer ... supports a
  clear business target - for example, speed, revenue growth, or a breakthrough customer
  experience" and ends with "a working prototype that people can see and touch" plus "a
  clear development path ... including regulatory, IT, and other considerations, to
  accelerate production and implementation" ([McKinsey, "Demystifying the
  hackathon"](https://www.mckinsey.com/capabilities/tech-and-ai/our-insights/demystifying-the-hackathon)).
- **Practical, tangible pitches.** Winning teams in McKinsey's Innovation Olympics were
  challenged "to make our pitch really practical and tangible, and not stay too
  theoretical, but to make it real, bring in client examples, and translate what our
  innovation will mean for our clients" ([McKinsey, "The Committed Innovator: Why
  innovation competitions
  work"](https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/the-committed-innovator-why-innovation-competitions-work)).
- **Distinctiveness and real-world validation.** Finalists in 2025 "had to not only
  demonstrate creativity and feasibility but also test their ideas with clients or
  external partners to validate real-world impact", and "judges this year also placed
  particular emphasis on distinctiveness ... differentiate them from existing solutions"
  ([McKinsey, "McKinsey's Innovation Olympics in
  action"](https://www.mckinsey.com/about-us/new-at-mckinsey-blog/mckinseys-innovation-olympics-in-action-where-creativity-meets-collaboration)).
- **Pilot-to-production economics.** McKinsey reports that most organizations are still
  experimenting or piloting AI, 62% are at least experimenting with agents, and just 39%
  attribute any EBIT impact to AI
  ([State of AI 2025](https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai-2025)).
  The follow-up work argues that the metric that matters is "completed work ROI" - the
  fully loaded cost to finish a job with humans, agents and deterministic systems relative
  to the value - and notes that in many workflows token costs are only 20-25% of variable
  run cost while human oversight is 70-75% ([Where AI agents pay
  off](https://www.mckinsey.com/capabilities/quantumblack/our-insights/where-ai-agents-pay-off-a-practical-guide-to-the-economics-of-agentic-workflows)).
  A blueprint for scaling agents includes "quantified business cases", explicit decision
  logic, a change plan and "KPIs tracking adoption and value realization rather than
  deployment activity" ([Stacking the
  odds](https://www.mckinsey.com/capabilities/operations/our-insights/stacking-the-odds-a-blueprint-for-successfully-scaling-agentic-ai)).

**Questions she will likely ask.** Who is the buyer and what budget line pays for this?
What is the cost of the wrong number today, and what is it with Crosscheck? What is the
unit economics at scale, including the human in the loop? What does adoption inside a bank
or a 200-person SaaS look like? What is the defensible position - why won't this be a
feature of a warehouse vendor in 18 months? What is the regulatory story (the repo's
Article 12 framing is careful and honest, but a partner will probe it)?

**What would earn her vote.** A one-page business case with a named buyer, a quantified
pain, a before/after workflow, a price hypothesis, a TCO sketch, an expansion path and a
clear "why now" - plus a demo she can repeat to a client in one sentence. Crosscheck has
the one-sentence story ("the system caught itself lying") but not the business case.

### 2.2 Sai Santhosh - AI Product Manager and Researcher

**What the profile rewards.** This is the most demanding dual lens: a product manager's
"is it valuable?" and a researcher's "is it true?".

- **Genuine incremental value, not AI for its own sake.** SVPG frames the AI PM's first
  job as making sure AI "deliver[s] genuine, incremental value to users and customers"
  and avoiding "AI solely for the sake of marketing or competitive parity"
  ([SVPG, "AI Product
  Management"](https://www.svpg.com/ai-product-management/)).
- **Evidence over a polished happy path.** A strong AI demo shows "the feature performing
  the job it was designed to do, across realistic conditions" and then "what happens when
  those conditions aren't ideal" - ambiguous requests, incomplete retrieval, contradictory
  sources, tool timeouts, uncertain model, consequential actions ([Marily Nika, "Your AI
  feature demo looks cool, should you
  ship?"](https://marily.substack.com/p/your-ai-feature-demo-looks-cool-should)).
- **Honest demos with limits and asks.** A repeatable framework is context (including one
  explicit non-goal), representative behavior from the production input distribution,
  honest limitations, and next steps/asks ([Institute PM, "AI Product Manager Demo
  Skills"](https://www.institutepm.com/knowledge-hub/ai-product-demo-skills)).
- **A minimum viable quality bar.** A useful MVQ defines an acceptable bar, a delight bar
  and a do-not-ship bar for failure rates ([Lenny's Newsletter, "Building AI product
  sense, part
  2"](https://www.lennysnewsletter.com/p/building-ai-product-sense-part-2)).
- **A wedge that can become a company.** The three-layer AI distribution frame - GTM
  wedge, PLG loop, moat flywheel - and its sharpest test: "if OpenAI launched this as a
  free button tomorrow, would we still have a reason to exist?"
  ([Product Faculty, "AI Distribution: A 3-Layer
  Framework"](https://productfaculty.com/blog/openais-product-leader-shares-3-layer/)).

**Questions she will likely ask.** What is the evaluation set and the error rate? How do
you know the two methods are independent, and what happens when they share a blind spot?
What happens on a question the system cannot verify? What is the model-vs-offline split,
and how do you measure prompt sensitivity? Is the novelty a protocol or a rebrand of
self-consistency? Who is the one user, and what is their retention loop?

**What would earn her vote.** A comparative evaluation against baselines (single agent,
self-consistency, LLM judge) with false-accept and false-dispute rates; a failure matrix;
a clear MVQ; and a demo that shows a failure handled well, not only a success.

### 2.3 Kobi Tioro - AI Product Leader

**What the profile rewards.** Product leaders judge the *shape* of the thing:

- **A finished product, not a technology demo.** Seasoned Devpost judges say they ask
  "is that finished product something that I would want to use?" and look for "a startup
  mindset" rather than a solution fitted to the hackathon
  ([Devpost, "How to win a hackathon: Advice from 5 seasoned
  judges"](https://info.devpost.com/blog/hackathon-judging-tips)).
- **A wedge, a loop and a moat.** The wedge has to deliver proof on first use, have an
  obvious storytelling handle and resist immediate displacement; the loop compounds; the
  moat defends ([Product Faculty](https://productfaculty.com/blog/openais-product-leader-shares-3-layer/)).
- **A defensible position in the AI value chain.** "AI itself is not a moat: it is a way to
  deliver value to customers"; the durable positions are becoming the system of record,
  workflow lock-in and deep vertical integrations ([a16z, "From Demos to Deals: Insights
  for Building in Enterprise AI"](https://a16z.com/insights-for-enterprise-ai-builders/)).
  At early stage, data and usage loops are the most critical moats, with data gravity,
  brand/trust and platform lock-in at scale ([Euclid VC, "How to Evaluate Moats in
  Vertical AI"](https://insights.euclid.vc/p/dude-wheres-my-moat)).

**Questions he will likely ask.** Who is the customer and what triggers a purchase? Why is
this a product rather than an eval feature? What is the distribution wedge? What is the
retention loop? What is the pricing and the expansion path? Why won't a warehouse or
observability vendor ship this next quarter?

**What would earn his vote.** One crisp ICP, one wedge, one loop, one moat, shown in a
demo that a non-engineer can retell. Crosscheck currently has three value propositions
competing for that slot.

### 2.4 The Zyrelyx sponsor judge(s)

The page's own judging paragraph says the panel scrutinizes "system architecture, fault
tolerance, orchestration reliability, and real-world impact". A sponsor engineer will read
`docs/ARCHITECTURE.md`, the protocol, the tests and the benchmark and will be the most
sympathetic to the deep work. They will also be the first to notice that the demo's
"model" is a deterministic policy and that both verification methods share an author.
Crosscheck's architecture is strong enough that this judge is the one most likely to
argue for it in deliberation - provided the artifacts are available to inspect.

### 2.5 Where the lenses agree and collide

| What the rubric calls it | McKinsey lens | Product leader lens | AI PM / researcher lens | Sponsor engineer lens |
| --- | --- | --- | --- | --- |
| Architecture | "Scalable operating model, TCO, governance" | "Can the product roadmap ride on it?" | "Is orchestration real, state correct, failure safe?" | "Show me the protocol, tests, latency" |
| Innovation | "Differentiated client value" | "Novel wedge, not a feature" | "Technical contribution, evaluated" | "New agentic pattern" |
| Utility | "Client impact and business case" | "User value and retention" | "Measured usefulness, MVQ" | "Solves a real workflow" |
| Demo | "Can I repeat it to a client?" | "Can I feel the product?" | "Does it show real behavior and failure?" | "Does it actually run?" |

They agree on: **a real user, a working end-to-end path, and evidence rather than
adjectives.** They collide on: how much weight to give *novelty* versus *commercial
proof*. The rubric resolves the collision in favour of architecture plus utility
(60% together), with innovation at 25%.

## 3. What this mix rewards in AI-agent submissions - six signals

### S1. Business impact: a buyer, a cost, and a before/after

Across the external rubrics sampled, "problem/impact" is typically 20-30% and is almost
always phrased as a real user plus a measurable outcome: "What real-world
problem/process is it solving/improving? What (measurable) impact does it have?"
([AWS AI Agent Global Hackathon](https://aws-agent-hackathon.devpost.com/)), "credible,
specific case for solving a real problem for a real audience"
([Agents for Humans Hackathon](https://agentsforhumans.devpost.com/rules)), "would real
people or businesses use this?" ([Miami AI
Hackathon](https://hackathon-mel-elevenlabs.devpost.com/rules)). Demo coaches push the
same shape: state the before, put a number on the pain, then show the after
([Boring Demos](https://boringdemos.com/posts/before-and-after-demo-structure)).

**What good looks like:** one user, one trigger, one quantified cost, one after state. Not
a market-size slide.

### S2. Clarity of the demo: the first 30 seconds decide

Devpost's own guidance is blunt: the video is often the first thing judges see and
sometimes the only thing, so within the first 30 seconds a judge should know what problem
you solve and for whom; use realistic demo content, not placeholders; show the working
project; make it easy to try ([Devpost, "How to make a winning hackathon demo
video"](https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video)). Judges in
a Devpost Build Session add that they want a clean README, an accurate architecture
diagram, and a demo that wows in the first 30 seconds; one judge explicitly says "don't
use AI voices. It feels less genuine to me" ([Devpost Build Session, "How to Win the All
Things Agentic Hackathon"](https://www.youtube.com/watch?v=DCXjvKmUIGY)).

Outcome-first structure beats a feature tour: buyers need "their situation ... the
outcome ... the proof", in that order, and the strongest AI demos show the end result
first and peel back the mechanism only when asked ([The Demo Scene, "How to Demo AI
Features So Buyers See the Value"](https://thedemoscene.com/blog/2026/11/23/how-to-demo-ai-features/);
[Oleg Sotnikov, "AI product demos that show what buyers will really
get"](https://oleg.is/blog/ai-product-demos-truth)).

**What good looks like:** a 60-90 second human-narrated cut: pain as a moment, the same
task before/after, one honest failure beat, the receipt, the one-liner, the ask. Then a
3-minute technical walkthrough for the engineer judge.

### S3. Defensible architecture: production-grade, not a framework flex

The Zyrelyx rubric asks for "production-grade engineering rather than thin API wrappers".
Comparable AI-agent events weight this heavily: AWS 50% technical execution + 10%
functionality; All Things Agentic 30% "architectural discipline"
("decouple systems, manage state and memory, secure credentials, and handle failures");
hack-use 20% technical depth ("reliability, autonomy, handling UI variance, and overall
architecture"); Iterate's sample scorecard 35% technical execution
([AWS](https://aws-agent-hackathon.devpost.com/),
[All Things Agentic](https://allthingsagentichackathon.devpost.com/),
[hack-use](https://hack-use.devpost.com/rules),
[Iterate](https://iterate.inc/blog/ai-hackathon-judging-criteria)).

What differentiates a defensible system from a demo: explicit state, typed contracts,
tool sandboxing, failure handling, observability, reproducibility and tests that prove
invariants. A hackathon judge's checklist is essentially "what happens when the model is
wrong, slow or unavailable?" ([Pranjul Rathour, "Judging AI hackathon
projects"](https://pranjulrathour.github.io/blog/judging-ai-hackathon-projects-what-to-check/)).

### S4. Commercial viability: wedge, unit economics, expansion, moat

The page's 1st prize asks for "undisputed commercial viability", so this is not optional
even though it is folded into utility. What investors and partners reward:

- **Wedge first, then loop, then moat** - proof on first use, expansion optionality, and a
  reason to exist if a foundation model ships the same button
  ([Product Faculty](https://productfaculty.com/blog/openais-product-leader-shares-3-layer/)).
- **Own the workflow, not the chat** - workflow capture, proprietary context and feedback
  loops, multi-model orchestration, distribution control and governance are the moats that
  survive model price declines ([Equidam, "Understanding AI Startups: Diligence, Revenue
  & Moats"](https://www.equidam.com/ai-startups-diligence-revenue-moats/)). "AI itself is
  not a moat" ([a16z](https://a16z.com/insights-for-enterprise-ai-builders/)).
- **Unit economics of completed work** - the fully loaded cost per finished job, including
  oversight, not the token bill ([McKinsey](https://www.mckinsey.com/capabilities/quantumblack/our-insights/where-ai-agents-pay-off-a-practical-guide-to-the-economics-of-agentic-workflows)).

### S5. Distinctiveness: a named pattern, not another agent demo

Zyrelyx explicitly scores "differentiation from existing market tools". McKinsey's judges
emphasize distinctiveness; Devpost judges say a project that "considered the judging
criteria" stands out versus one that shoehorned an idea into the event
([McKinsey](https://www.mckinsey.com/about-us/new-at-mckinsey-blog/mckinseys-innovation-olympics-in-action-where-creativity-meets-collaboration),
[Devpost](https://info.devpost.com/blog/hackathon-judging-tips)). The most memorable
hackathon winners are explainable in one sentence and deep underneath
(`docs/research/past-winners.md` makes the same observation from 10 winners).

**What good looks like:** a named pattern ("cross-examination protocol for agents"),
a contrast table against the nearest three approaches, and a demo where the novelty
changes the outcome.

### S6. Credibility: evidence, honesty, reproducibility

Judges reward teams that show their work and punish ambiguity: "ambiguity is a red flag,
and also projects that lack detail and code" ([Devpost
judges](https://info.devpost.com/blog/hackathon-judging-tips)). Honest scope judgement is
its own criterion in practitioner rubrics
([Pranjul Rathour](https://pranjulrathour.github.io/blog/what-hackathon-judges-look-for/)),
and a reproducibility story (one command, pinned deps, CI) is part of "technical
execution" in AI-specific scorecards
([Iterate](https://iterate.inc/blog/ai-hackathon-judging-criteria)).

**What good looks like:** every headline number regenerated by a script, a known-limits
section, and a live URL a judge can click without installing anything.

## 4. Criterion by criterion: what "excellent" looks like

### 4.1 Technical Architecture & Engineering Depth (35%)

> "Evaluates the underlying system design, multi-agent orchestration logic, tool-use
> reliability, state/memory management, latency optimization, and overall code quality.
> Judges look for production-grade engineering rather than thin API wrappers."

**Excellent, for this panel**

- An orchestration core that is *the product*, with an explicit state machine and
  invariants enforced in code rather than in prompts.
- A real model in the loop, plus a deterministic fallback, and evidence of which is which.
- State that survives crashes and can be replayed; typed agent I/O with validation and
  repair; tool sandboxing with least privilege; budgets, timeouts and circuit breakers.
- Measured latency, throughput and cost - and a scale envelope with a documented next
  step, not a promise.
- Tests that prove the invariants and the failure paths; fault injection; CI; a
  one-command reproducible setup.
- An architecture diagram that matches the code, ADRs for the non-obvious choices, and an
  explicit trust-boundary table.
- A clear answer to "why not LangGraph/Temporal/AgentCore?" that is about the invariants
  you need, not about not-invented-here.

**What each judge uses to settle it**

| Judge | The evidence that convinces them |
| --- | --- |
| McKinsey AP | A deployment and operating-model story: TCO, oversight cost, governance, who runs it, what breaks in a client environment. |
| AI PM / researcher | An evaluation showing the orchestration does what it claims; failure-mode coverage; reproducible traces. |
| Product leader | Proof the architecture supports a roadmap and a business, not just a demo. |
| Sponsor engineer | The code, the protocol invariants, the sandbox, the benchmark, the tests. |

**Reads as weak:** a demo that never calls a model; a verifier written by the same author
as the proposer; single-node SQLite with in-memory data presented as "production
surface"; latency numbers measured on the offline policy without a disclaimer.

### 4.2 Innovation & Originality (25%)

> "Assesses the novelty of the problem-solving approach, creative application of
> autonomous AI workflows, and differentiation from existing market tools. Highlights
> projects introducing genuinely new agentic patterns or technical capabilities."

**Excellent, for this panel**

- A named pattern with a crisp definition, a contrast class and a reason it is new.
- A demonstration where the novelty produces a visibly different outcome (catches an
  error a conventional approach accepts), not just a different diagram.
- Evidence that the pattern generalizes beyond the demo: a second domain, a plugin point,
  an API others can call.
- Market awareness: a short "how this differs from X, Y, Z" with real names.
- For the researcher: a contribution that can be stated as a hypothesis and tested.

**What each judge uses to settle it**

| Judge | The evidence that convinces them |
| --- | --- |
| McKinsey AP | "Why is this different from what our clients already buy, and why does the difference matter to a CFO?" |
| AI PM / researcher | A head-to-head evaluation against the obvious baselines; an ablation of the novel mechanism. |
| Product leader | A one-sentence wedge that is not a feature of an incumbent. |
| Sponsor engineer | A genuinely new mechanism, not a repackaged framework. |

**Reads as weak:** "two agents check each other" without independence; novelty claimed in prose but not evaluated; "proof-carrying" as jargon a judge has to decode.

### 4.3 Real-World Utility & Scalability (25%, possibly twice)

> "Measures practical business or developer impact, commercial viability,
> security/guardrail readiness, and how effectively the solution can scale to real-world
> production workloads and enterprise users."

**Excellent, for this panel**

- A named user *and* buyer, with a trigger event ("an analyst has to defend a number in a board deck tomorrow").
- A quantified cost of the status quo and a value per run, with assumptions shown.
- A before/after workflow and a clear adoption path inside one organisation.
- Evidence of demand: design-partner interviews, a waitlist, a pilot, a letter of intent, revenue. Any of these beats a market-size slide.
- A pricing hypothesis, unit economics (including human oversight), and an expansion path.
- Enterprise readiness: authn/authz, SSO/RBAC, multi-tenancy, retention, data residency, connectors, audit export, SLAs. "Guardrail readiness" is explicitly in the rubric.
- A scale story: measured envelope, the bottleneck, the path to Postgres/queue/object storage, and the cost curve.
- A moat: workflow capture, proprietary data loop, distribution, trust/governance.

**What each judge uses to settle it**

| Judge | The evidence that convinces them |
| --- | --- |
| McKinsey AP | A business case with a buyer, a budget line, a quantified ROI and an adoption plan. |
| AI PM / researcher | A measured user outcome and a credible MVQ. |
| Product leader | Wedge, loop, moat, pricing, expansion. |
| Sponsor engineer | Security posture, scale measurements, operational readiness. |

**Reads as weak:** "we have no users yet" stated three ways; three ICPs; no price; a
technical-scale table mistaken for a commercial-scale story; enterprise claims backed by
optional auth and single-user SQLite.

### 4.4 Execution & Demo Clarity (15%)

> "Evaluates the completeness of the working prototype, user experience, documentation
> clarity, and the quality of the live deployment and technical walkthrough video
> demonstrating end-to-end agent execution."

**Excellent, for this panel**

- A 60-90 second hero video in a human voice: pain as a moment, before/after on the same
  task, the magic moment named out loud, one honest failure beat, proof (receipt/verify),
  one-liner, ask.
- A 2-4 minute technical walkthrough: architecture, the actual code path, failure handling,
  tests, deployment.
- A live URL that works logged-out, a public repo with a README a judge can skim in two
  minutes, and a one-command local run.
- Realistic data and a real model, or an explicit label when neither is possible.
- Captions, transcripts, a judge pack, and a submission page that is self-contained.

**What each judge uses to settle it**

| Judge | The evidence that convinces them |
| --- | --- |
| McKinsey AP | Can she retell it in one sentence to a client after 90 seconds? Is there an ask? |
| AI PM / researcher | Does the demo show representative behavior and failure handling, or a cherry-picked happy path? |
| Product leader | Does it feel like a product a real person would use, with a coherent UX? |
| Sponsor engineer | Does it run, and does the repo match the claims? |

**Reads as weak:** an unpublished video or repo; an AI voice; a dense mechanism-first cut; an aha that requires domain knowledge; a demo with no failure and no ask.

## 5. Gap analysis for Crosscheck

The unit of analysis is the whole repository and submission package
(`/data/workspace/zyrelyx-hackathon`), read as a judge would: Devpost page first, video
second, repo third.

### 5.1 What is genuinely strong

| Strength | Evidence |
| --- | --- |
| A real protocol, not a prompt chain | `docs/ARCHITECTURE.md` (state machine, five invariants, trust-boundary table); `src/crosscheck/protocol.py` |
| State and memory that survive failure | Event-sourced, hash-chained log; `crosscheck resume`; crash-resume test (`tests/test_e2e.py`) |
| Tool reliability | Read-only in-memory SQLite, statement allowlist, row/time limits, no filesystem tool; `src/crosscheck/tools/sql.py` |
| Artifact-authoritative claims | A stated number that disagrees with the query artifact is corrected by the protocol (`src/crosscheck/orchestrator.py`) |
| Verification is structural | Method derived from artifact kind, not agent-declared labels; invariant #2 in `docs/ARCHITECTURE.md` |
| Receipts that prove the correction | Rejected attempt and ruling are re-executed, not just the final answer (`src/crosscheck/receipts.py`, `tests/test_e2e.py`) |
| Engineering discipline | 406 tests collected in this environment, 93% line coverage, mutation catalogue 73/73 killable, ruff/mypy clean, CI, Docker |
| Measured, not claimed | `docs/BENCHMARK.md`, `docs/LOADTEST.md`, `docs/SCALE.md` (50k orders / 188,656 rows -> 2.1 s, 164 MB) |
| Honesty | `README.md` "Known limitations" and "What this cannot catch"; `docs/FAQ.md` |
| Legibility effort | `docs/JUDGE_PACK.md`, 8 docs pages, 3 video cuts, transcripts, captions |
| Integration surface | MCP server (`ask_data`, `verify_receipt`, `list_datasets`), Python SDK, dataset uploads, SQLite source |

This is well above the median hackathon submission on the 35% criterion. The repo's own
independent panel rounds put architecture at 8/8/8 and later rounds at 6.1-7.3 overall
(`docs/JUDGES.md`); the self-assessed 9s in the same file were explicitly retracted as
"optimistic".

### 5.2 Through a McKinsey lens: the commercial gap

**Likely objection (inferred):** *"This is an impressive engineering artifact, but I cannot see the business. Who pays, for what, and why now? You have three products in one repository and no customer."*

Why it lands:

- **No buyer, no price, no economics.** `docs/FAQ.md` #9: "Honest answer: it is not
  validated ... There are no users, revenue or testimonials claimed." The submission has no
  pricing, TAM, ROI or unit-economics section (`submission/SUBMISSION.md`).
- **Three competing value stories**: audit receipt for regulated teams, training-data
  flywheel for model teams, and MCP tool for agent platforms (`docs/PRODUCT_SPEC.md`,
  `README.md`). Each implies a different buyer. A partner will ask which one is the
  company.
- **Enterprise readiness is thin relative to the claim of "production surface"**: single-user,
  optional bearer auth, no SSO/RBAC/multi-tenancy, SQLite, in-memory dataset, no
  Postgres/Snowflake connectors (`README.md` "Known limitations" #5; `docs/FAQ.md` #5).
- **The scale evidence is technical, not commercial.** `docs/SCALE.md` measures rows and
  milliseconds; it does not measure accounts, revenue, margin or oversight cost - the
  "completed work ROI" a partner cares about.
- **The aha is a data-engineering bug.** A join fan-out is compelling to an analyst or an
  engineer; a partner will ask "so what does this change for a CFO?" The answer exists
  (a wrong number in a board deck), but it is not the centre of the demo.
- **The regulatory framing is careful but thin.** The submission says the receipt is "the
  shape of that record" and explicitly "not a compliance claim" (`submission/SUBMISSION.md`).
  That honesty is good; a partner will still ask about audit export, retention, controls and
  who signs off.
- **No change-management story.** McKinsey's hackathon material emphasizes the development
  path and the operating model. Crosscheck has a Docker command, not an adoption plan.

**Counterweight.** The receipt is a real, tangible artifact a consultant can imagine
showing a client. The "system caught itself lying" moment maps to a genuine enterprise
anxiety. With a one-page business case and one ICP, this gap is closable in days.

### 5.3 Through a product-leader lens: the wedge and the model

**Likely objection (inferred):** *"It is a very well-built verification engine, but I cannot tell if it is a product, a feature, or a platform - and the demo does not show an AI model doing anything."*

Why it lands:

- **No model in the recorded demo.** `README.md` "Known limitations" #1: the video's
  reasoning is the deterministic offline policy. `submission/SUBMISSION.md` repeats it.
  For an AI product leader this reads as "rules engine with agent labels", even though
  `tests/test_llm_path.py` proves the model path works.
- **The wedge is not chosen.** Analyst tool? Platform primitive? MCP utility? Each has a
  different retention loop and distribution. The Product Faculty test - what remains if
  OpenAI ships the button free? - has no written answer.
- **No distribution or retention story.** Open source Apache-2.0 is a distribution choice,
  but there is no loop, no collaboration, no sharing, no integrations beyond MCP/SDK.
- **The demo is dense.** The 73s cut spends its middle on row counts (131 -> 150) and
  metric families; the business consequence gets ~12 seconds at the top. A product leader
  may admire it without feeling it.
- **AI voice.** The narration was produced with `edge-tts` (`submission/SUBMISSION.md`,
  "Technologies used"), and a Devpost judge explicitly flags AI voices as less genuine
  ([Build Session](https://www.youtube.com/watch?v=DCXjvKmUIGY)). This is a small,
  cheap-to-fix credibility tax.
- **The product surface is broad but shallow in places**: console, runs, docs, MCP, SDK -
  but no sharing, no team collaboration, no real connector, no billing.
- **No pricing.** A product leader will ask how it makes money; the repo deliberately does
  not answer.

**Counterweight.** The receipt and the dispute flip are genuinely product-shaped. A
90-second human-narrated cut that leads with the wrong-number-in-a-board-deck moment,
shows the refusal path, and ends with one ICP would change this read substantially.

### 5.4 Through an AI PM/researcher lens: the evaluation gap

**Likely objection (inferred):** *"You claim a new verification pattern. Where is the evaluation that it works better than a single agent, self-consistency or an LLM judge - and where does it fail?"*

Why it lands:

- **No head-to-head benchmark.** The repo has a metric contract
  (`tests/test_metric_contract.py`), mutation testing and a second SQL engine in tests -
  strong engineering evidence - but no table of detection rate, false-accept rate,
  false-dispute rate, latency or cost versus baselines.
- **Same-author independence.** Both methods were written by the same author
  (`README.md` "Known limitations" #2; `docs/FAQ.md` #11). Structural independence is a
  real mitigation, not a cure. A researcher will call this the central threat to validity.
- **The model path is tested against a scripted gateway**, not a real model, so prompt
  sensitivity, model variance and cost are unmeasured (`README.md`; `tests/test_llm_path.py`).
- **The refusal boundary is narrow by design** (one claim per run; no rankings, trends,
  rates, relative dates). That is honest and safe, but it narrows the demonstrated utility.
- **Generalization is asserted from two hand-written metric packs**, not from an
  independent third-party pack.
- **The "independent panel" in `docs/JUDGES.md` is internal** - useful signal, not external
  validation.

**Counterweight.** The metric contract, the constructed-truth oracle, the second engine
and the mutation catalogue are exactly the instincts a researcher respects. A small,
honest comparative evaluation would convert respect into a high score.

### 5.5 Through a sponsor-engineer lens: the architecture gaps

**Likely objection (inferred):** *"Excellent protocol and tests - but show me a real model driving it, and convince me the verifier is not just your own second opinion."*

Why it lands:

- No model-backed trace in the demo; latency and scale numbers are explicitly for the
  offline policy (`docs/SCALE.md`).
- Single-process SQLite and in-memory datasets; the production path is documented, not
  built (`docs/SCALE.md`).
- The "multi-agent" system is four typed roles in a protocol; an engineer may argue it is
  a workflow with agent-shaped steps. The counter - the protocol decides admissibility,
  not the LLM - is strong but needs to be said out loud.
- No explicit answer to "why not LangGraph/Temporal/AgentCore?" in the submission. The
  competitor research covers adjacent products, but not orchestration frameworks
  (`docs/research/competitors.md`).

**Counterweight.** This judge is the most likely to be persuaded by the code. The protocol
invariants, the artifact-derived method check, the resume path and the mutation catalogue
are genuinely strong.

### 5.6 Risk register

| Risk | Will a judge notice? | Severity | Current mitigation | Residual |
| --- | --- | --- | --- | --- |
| Demo runs offline policy, not a model | Very likely (AI PM, researcher, engineer) | High for Innovation/Architecture | Documented; LLM path tested; provider-agnostic | Still "no AI on screen" |
| Same-author verifier | Likely (researcher, engineer) | High for Innovation | Structural independence, second engine in tests, mutation testing | Central validity threat |
| No users / price / unit economics | Very likely (McKinsey, product) | High for Utility | Honest FAQ; training-export and audit framing | No commercial evidence |
| Three ICPs / no wedge | Likely (product, McKinsey) | Medium-high | Competitor map; product spec | Story is split |
| Repo and video unpublished; URL sandbox-bound | Certain (all) | High for Demo / disqualification risk | Docker path, static replay, `git bundle` | Placeholders remain |
| AI voice narration | Maybe (product) | Low-medium | Captions, transcripts | Cheap to fix |
| Dense demo / technical aha | Likely (McKinsey, product) | Medium | Judge pack, multiple cuts | Needs a business-first recut |
| Enterprise readiness thin | Likely (McKinsey, engineer) | Medium | Security headers, auth, rate limits | No SSO/RBAC/multi-tenancy |
| Stale claims in docs (`DEMO_SCRIPT.md` old numbers; `docs/JUDGES.md` final "one metric family") | Maybe (engineer) | Low | Later iterations correct them elsewhere | Documentation drift |
| Live URL dies when sandbox stops | Certain after judging | High if checked later | Docker + static replay | Durable deploy needed |

### 5.7 Honest scorecard

My estimate from the rubric and the panel mix - a judgment, not a measurement. The
repo's own independent panel rounds landed in the same range (`docs/JUDGES.md`).

| Criterion | Weight | Likely band now | Cap | What would lift it |
| --- | ---: | --- | --- | --- |
| Architecture | 35% | 7.5-8.5 | Offline demo, same-author verifier | Real model trace; independent verifier; "why this protocol" answer |
| Innovation | 25% | 7-8 | No head-to-head evaluation | Comparative benchmark; a second independent method |
| Utility | 25% | 4.5-6 | No buyer/price/users; three ICPs | One-page business case; design-partner evidence; enterprise readiness page |
| Demo | 15% | 6-8 | Unpublished video/repo; AI voice; dense cut | Publish links; human-voice, outcome-first recut |
| **Weighted** | 100% | **~6.5-7.3** | | **~7.8-8.4 with the five changes** |

## 6. Five changes, ranked by expected score impact per unit effort

How to read the ranking: impact and effort are my 1-5 estimates (impact 5 = moves more
than one criterion by a full band; effort 5 = a week). The ratio is the ranking key. The
rubric weights mean a point of Utility is worth as much as a point of Innovation and more
than a point of Demo, which is why commercial work ranks above polish.

| Rank | Change | Main criterion | Impact | Effort | Ratio | Why it ranks here |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | Publish repo, video and a durable live URL; remove every placeholder | Demo, Architecture | 5 | 1 | 5.0 | Nothing else counts if a judge cannot open it. Hours of work, protects everything. |
| 2 | Write the one-page business case and pick one ICP | Utility | 4 | 2 | 2.0 | Directly targets the weakest 25% (or 50%) for the two business judges. |
| 3 | Recut the hero demo: human voice, before/after, failure beat, ask | Demo (+ halo) | 4 | 2 | 2.0 | The video is the first thing seen and gates the rest; low cost, broad effect. |
| 4 | Add a comparative evaluation table against baselines | Innovation, Architecture | 3.5 | 3 | 1.17 | Answers the researcher's central question without external credentials. |
| 5 | Put a real model-backed run on camera and measure it | Architecture, Innovation | 4 | 3.5 | 1.14 | Kills the "where is the AI?" objection; effort and prerequisite (a model endpoint) lower the ratio. |

### #1 - Publish everything a judge needs, and make it durable

**What.** Push the `git bundle` to a public GitHub repo, upload the hero and walkthrough
videos to YouTube (public or unlisted), deploy the app to a durable host (Fly.io, Render,
Railway, a small VM) or keep the sandbox alive through January 8 and say so on the page,
and replace every `[TO CONFIRM]` in `submission/SUBMISSION.md`.

**Why this panel.** Devpost's own guidance: judges often cannot install the project, so
the video and repo are the proof ([Devpost](https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video)).
The Zyrelyx rules warn that entries "missing required links, repositories, or media after
the deadline may be disqualified". A McKinsey judge will not chase a dead link; a product
leader will not score what they cannot see.

**Concrete steps.** `gh repo create crosscheck --public --source=. --remote=origin --push`
(or a manual remote); upload `docs/demo/crosscheck-demo.mp4` and
`docs/demo/crosscheck-walkthrough.mp4`; deploy with the existing Dockerfile; add a
"Judge quickstart" block at the top of the README with three links and a 60-second path;
run `scripts/audit_submission.py` until it passes.

**Done when.** A logged-out browser can open the repo, the video and the live console; the
README's first screen has all three; no placeholder remains.

### #2 - Write the one-page business case and collapse to one ICP

**What.** Add `docs/BUSINESS_CASE.md` (and a short version on the Devpost page and landing
page): one ICP, one trigger, one quantified pain, one before/after, one price hypothesis,
one unit-economics sketch, one expansion path, one bottom-up TAM, one "why now", and a
"what is evidence vs hypothesis" table.

**Why this panel.** Utility is 25% (or 50% if the duplicate row is real), the 1st prize
says "undisputed commercial viability", and the McKinsey judge will evaluate exactly this.
McKinsey's agent-economics work gives the frame: completed-work ROI, fully loaded cost
including oversight, fixed-cost amortization and reuse
([McKinsey](https://www.mckinsey.com/capabilities/quantumblack/our-insights/where-ai-agents-pay-off-a-practical-guide-to-the-economics-of-agentic-workflows)).
The product judges will want the wedge/loop/moat version
([Product Faculty](https://productfaculty.com/blog/openais-product-leader-shares-3-layer/)).

**Concrete steps.** Choose one: *"audit receipts for teams that must defend AI-produced
numbers"* is the strongest wedge because it has a buyer, a trigger and a compliance tail;
keep the training flywheel and the MCP tool as expansion, not as the pitch. Quantify a
wrong-number incident (analyst hours, rework, audit exposure) with clearly labelled
assumptions. Add a simple price: e.g. per seat or per verified run. Sketch unit economics:
model tokens + human oversight + hosting per 1,000 verified answers. Add a bottom-up TAM
for the wedge (analysts at companies above X employees who must defend numbers). Name the
three nearest incumbents and the one thing Crosscheck does that they do not.

**Done when.** A judge can read one page and repeat: who buys, why, what it costs, why it
wins. Every number is labelled evidence or assumption.

### #3 - Recut the hero demo around the business moment

**What.** A 75-90 second cut with a human voice: (0:00) a wrong number going into a board
deck; (0:10) the same question answered by a single agent with false confidence; (0:20)
Crosscheck disputes it, shows the two derivations, the ruling; (0:40) the retry and the
receipt; (0:55) one refusal ("it declines what it cannot verify"); (1:05) the receipt
verifies in a terminal; (1:15) one-liner + repo + ask. Keep the existing technical
walkthrough for the engineer judge.

**Why this panel.** The video is the first thing seen; the first 30 seconds decide
([Devpost](https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video)).
Outcome-first and before/after structure is what demo coaches recommend
([The Demo Scene](https://thedemoscene.com/blog/2026/11/23/how-to-demo-ai-features/),
[Boring Demos](https://boringdemos.com/posts/before-and-after-demo-structure)). A human
voice addresses the AI-voice objection. The refusal beat is a product-leader signal
("knows when not to answer") that few submissions show.

**Concrete steps.** Reuse the existing frames and transcripts; write a new script in
plain language; record with a real voice (a team member or a volunteer); keep captions;
add one terminal shot of `crosscheck verify`; cut the metric-family card to five seconds
or move it to the technical cut.

**Done when.** A non-technical viewer can explain the product after one watch, and every
claim in the narration appears on screen within five seconds.

### #4 - Add a comparative evaluation table against baselines

**What.** A small, reproducible benchmark: N business questions with known answers and
injected hazards (join fan-out, duplicate rows, temporal history, wrong filter). Compare
Crosscheck against (a) a single SQL agent, (b) self-consistency (3 samples), (c) an LLM
judge on prose. Report accepted-correct, rejected-wrong, false accepts, false disputes,
median latency and cost per answer. Add one ablation: remove the different-method
invariant and measure what gets accepted.

**Why this panel.** This is the researcher PM's central question, and it also strengthens the innovation claim ("the pattern works", not just "the pattern is new"). Iterate's scorecard gives 30% to "evidence of performance" and asks teams to explain where they struggle
([Iterate](https://iterate.inc/blog/ai-hackathon-judging-criteria)). Devpost judges reward
teams that show what failed, not only what passed
([Devpost](https://info.devpost.com/blog/hackathon-judging-tips)).

**Concrete steps.** Reuse the metric contract's constructed-truth generator; script it in
`scripts/bench_compare.py`; put the table in `docs/EVALUATION.md`, the README and the judge
pack; report where Crosscheck is *not* better (cost, latency, narrow coverage).

**Done when.** The table is reproducible in one command, honestly reports weaknesses, and
gives a researcher a reason to believe the protocol adds value over the baseline.

### #5 - Put a real model-backed run on camera and measure it

**What.** If any OpenAI-compatible endpoint is available (or a local model can run), record
one run with `CROSSCHECK_MODEL_BASE_URL` set, showing the model writing the SQL, the
verifier recomputing, the dispute, the adjudication and the retry. Add a measured table:
offline policy vs model-backed (latency, tokens, cost, success rate). If no model can run,
record the scripted-gateway path and label it explicitly; add a `make model-bench` target
so a judge with a key can reproduce it in one command.

**Why this panel.** The AI PM, the researcher and the sponsor engineer will all ask "where is the model?". McKinsey's own "seize the agentic advantage" work argues for designing scale with economic sustainability, not just technical robustness
([McKinsey](https://www.mckinsey.com/capabilities/quantumblack/our-insights/seizing-the-agentic-ai-advantage)),
so the cost/latency measurement doubles as a business input.

**Concrete steps.** Add a `.env.example` model block; run the demo question and one refusal
question; capture the trace; add the numbers to `docs/BENCHMARK.md`; put a 10-second clip
in the hero video and a 60-second segment in the walkthrough.

**Done when.** A judge sees a real model driving the agents, and the cost/latency is measured rather than asserted. If the prerequisite cannot be met, say so on the submission page and keep the offline honesty - but expect the objection to remain.

### Considered but ranked lower

- **A second, independently sourced verifier** (e.g. a fresh implementer working only from
  the spec, or an external library/oracle). High impact on the strongest objection, but
  multi-day effort and still same-team. Impact 3.5 / effort 4.
- **Design-partner interviews or a pilot letter.** High impact on Utility, but requires
  external access and permission; uncertain in this environment. Impact 3.5 / effort 4.
- **Enterprise-readiness page** (SSO/RBAC, multi-tenancy, Postgres/queue roadmap, retention,
  audit export). Good for the McKinsey judge, mostly documentation. Impact 2 / effort 2.
- **README front-door rewrite** (one-page pitch, move detail to docs). Cheap and broad but
  small absolute impact. Impact 1.5 / effort 1.
- **Adding a third-party metric pack** to prove the extension point. Nice for the engineer,
  not decisive for the panel. Impact 1.5 / effort 2.

## 7. Confidence and limits

- **High confidence:** the official weights, rubric text, prize language, deliverables and
  judge names; the repository facts cited with file paths; the 406 collected tests.
- **Medium confidence:** what the three judge profiles reward, inferred from their roles
  and from public McKinsey / product / Devpost material.
- **Low confidence:** the exact preferences of Carmen Ragg, Sai Santhosh and Kobi Tioro
  as individuals. No public judging record was found, and I did not speculate about their
  personal views. The panel may also change before judging.
- **Unknown:** whether the duplicated "Real-World Utility & Scalability (25%)" row is a
  rendering error or a real double weight. Treat it as real for planning; it costs nothing
  to be wrong in that direction.
- **Not verified:** the exact video length the organizers will prefer (the Resources page
  reportedly says 2-4 minutes; the current cuts are 63-73 seconds and 1:41). Producing a
  3-minute technical walkthrough as well as the short hero cut is the safe path - the repo
  already has the walkthrough.

## 8. Sources

All accessed 2026-12-23 unless noted.

**Official event**

- Zyrelyx Global AI Hackathon, Devpost overview: <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Same page through the reader (used because Devpost blocks direct fetches): <https://r.jina.ai/https://zyrelyx-global-ai-hackathon.devpost.com/>
- Rules: <https://zyrelyx-global-ai-hackathon.devpost.com/rules>
- Resources: <https://zyrelyx-global-ai-hackathon.devpost.com/resources>

**McKinsey material (for the McKinsey judge profile)**

- "Demystifying the hackathon": <https://www.mckinsey.com/capabilities/tech-and-ai/our-insights/demystifying-the-hackathon>
- "The Committed Innovator: Why innovation competitions work": <https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/the-committed-innovator-why-innovation-competitions-work>
- "McKinsey's Innovation Olympics in action": <https://www.mckinsey.com/about-us/new-at-mckinsey-blog/mckinseys-innovation-olympics-in-action-where-creativity-meets-collaboration>
- "The State of AI: Global Survey 2025": <https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai-2025>
- "Where AI agents pay off: a practical guide to the economics of agentic workflows": <https://www.mckinsey.com/capabilities/quantumblack/our-insights/where-ai-agents-pay-off-a-practical-guide-to-the-economics-of-agentic-workflows>
- "Stacking the odds: A blueprint for successfully scaling agentic AI": <https://www.mckinsey.com/capabilities/operations/our-insights/stacking-the-odds-a-blueprint-for-successfully-scaling-agentic-ai>
- "Seizing the agentic AI advantage": <https://www.mckinsey.com/capabilities/quantumblack/our-insights/seizing-the-agentic-ai-advantage>

**Hackathon judging / Devpost guidance**

- Devpost, "Understanding hackathon submission and judging criteria": <https://info.devpost.com/blog/understanding-hackathon-submission-and-judging-criteria>
- Devpost, "How to make a winning hackathon demo video": <https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video>
- Devpost, "How to win a hackathon: Advice from 5 seasoned judges": <https://info.devpost.com/blog/hackathon-judging-tips>
- Devpost Help, "Judging & public voting": <https://help.devpost.com/article/64-judging-public-voting>
- Devpost Help, "Video-making best practices": <https://help.devpost.com/article/84-video-making-best-practices>
- Devpost Build Session, "How to Win the All Things Agentic Hackathon: Judging Criteria Live Q&A": <https://www.youtube.com/watch?v=DCXjvKmUIGY>
- Iterate, "AI Hackathon Judging Criteria and a Scorecard You Can Use": <https://iterate.inc/blog/ai-hackathon-judging-criteria>
- Pranjul Rathour, "What hackathon judges actually look for": <https://pranjulrathour.github.io/blog/what-hackathon-judges-look-for/>
- Pranjul Rathour, "Judging AI hackathon projects": <https://pranjulrathour.github.io/blog/judging-ai-hackathon-projects-what-to-check/>

**Comparable AI-agent rubrics**

- AWS AI Agent Global Hackathon: <https://aws-agent-hackathon.devpost.com/>
- All Things Agentic Hackathon: <https://allthingsagentichackathon.devpost.com/>
- hack-use: Computer-Use Agents Hackathon: <https://hack-use.devpost.com/rules>
- UiPath AgentHack: <https://uipath-agenthack.devpost.com/>
- Miami AI Hackathon (Mel + ElevenLabs): <https://hackathon-mel-elevenlabs.devpost.com/rules>
- Agents for Humans Hackathon: <https://agentsforhumans.devpost.com/rules>
- ITKAN AI Hackathon judging: <https://www.itkan.one/I-Hackathon/judging>
- Microsoft "AI Unlocked" evaluation criteria: <https://microsoft.acehacker.com/aiunlocked/resources/Evaluation-Criteria.pdf>

**Product, demo and AI-PM sources**

- SVPG, "AI Product Management": <https://www.svpg.com/ai-product-management/>
- Marily Nika, "Your AI feature demo looks cool, should you ship?": <https://marily.substack.com/p/your-ai-feature-demo-looks-cool-should>
- Institute PM, "AI Product Manager Demo Skills": <https://www.institutepm.com/knowledge-hub/ai-product-demo-skills>
- Lenny's Newsletter, "Building AI product sense, part 2": <https://www.lennysnewsletter.com/p/building-ai-product-sense-part-2>
- Product Faculty, "AI Distribution: A 3-Layer Framework": <https://productfaculty.com/blog/openais-product-leader-shares-3-layer/>
- The Demo Scene, "How to Demo AI Features So Buyers See the Value": <https://thedemoscene.com/blog/2026/11/23/how-to-demo-ai-features/>
- Oleg Sotnikov, "AI product demos that show what buyers will really get": <https://oleg.is/blog/ai-product-demos-truth>
- Boring Demos, "Deconstructed: The 'Before-and-After' Demo That Makes Value Obvious": <https://boringdemos.com/posts/before-and-after-demo-structure>
- Atlassian Team Playbook, "Demos of AI Use Cases": <https://www.atlassian.com/team-playbook/plays/ai-demos>
- AI Engineer, "Your AI Product Will Fail Unless You Can Explain It": <https://ai.engineer/talks/d_Ftrl3vfV0-your-ai-product-will-fail-unless-you>

**Defensibility and commercial viability**

- a16z, "From Demos to Deals: Insights for Building in Enterprise AI": <https://a16z.com/insights-for-enterprise-ai-builders/>
- NFX, "How AI Companies Will Build Real Defensibility": <https://www.nfx.com/post/ai-defensibility>
- Euclid VC, "How to Evaluate Moats in Vertical AI": <https://insights.euclid.vc/p/dude-wheres-my-moat>
- Defiant, "Defensibility in the AI Era": <https://defiant.vc/perspectives/defensibility-in-the-ai-era>
- Equidam, "Understanding AI Startups: Diligence, Revenue & Moats": <https://www.equidam.com/ai-startups-diligence-revenue-moats/>
- Bessemer, "Ten principles for building strong vertical AI businesses": <https://www.bvp.com/atlas/part-iv-ten-principles-for-building-strong-vertical-ai-businesses>

**Repository evidence**

- `README.md`, `docs/ARCHITECTURE.md`, `docs/PRODUCT_SPEC.md`, `docs/JUDGE_PACK.md`,
  `docs/JUDGES.md`, `docs/FAQ.md`, `docs/SCALE.md`, `docs/BENCHMARK.md`,
  `docs/LOADTEST.md`, `submission/SUBMISSION.md`, `docs/challenge-brief.md`,
  `docs/research/past-winners.md`, `docs/research/competitors.md`,
  `docs/research/decision.md`, `docs/research/demo-and-writeup.md`.
