# What wins AI-agent hackathons (2024-2026)

**Compiled 2026-12-23 for Crosscheck (Zyrelyx Global AI Hackathon).**

Companion to [`past-winners.md`](./past-winners.md) (2026-12-22), which profiles ten winners in
detail. This document adds the 2026 winner lists, judges' and participants' own accounts, and an
explicit read on the winner-vs-finalist gap for Crosscheck.

## The short version

1. Winning AI-agent entries are **one person's problem, one workflow, one working demo, one
   sentence**. Technical depth is necessary, not sufficient.
2. The strongest technical pattern is **a deterministic core with the model constrained at the
   edges** - which is already Crosscheck's architecture.
3. Strong finalists usually lose on **legibility, demo craft and completeness**, not on
   engineering.
4. Crosscheck's biggest risks are not its protocol or its tests. They are **no public repo or
   hosted video yet**, **no real model on screen**, and **no person in the story**.
5. The five highest-leverage moves are at the end.

## Method and evidence standard

- **Question.** What separates winners from strong finalists in AI/agent hackathons from
  2024-2026, especially on Devpost, and which of those lessons apply to Crosscheck?
- **Sources.** Primary sources first: official event pages, official winner announcements and
  rubrics. Then first-hand accounts by judges and participants. Then self-published analyses,
  clearly labelled as secondary.
- **Verification.** Every external claim in this document links to the page that carries it.
  Where a number is self-reported by a team, it is marked *team-reported*. Where a claim is my
  inference rather than something a judge or organizer said, it is marked *inference*. Judge
  comments are rare: most Devpost hackathons publish only the winner list, so "why this lost" is
  almost never official.
- **Access limits.** Devpost sits behind Cloudflare and returns 403 to plain fetchers. Pages were
  read through the `r.jina.ai` reader or through search-engine extracts, as in the companion
  document. Some organizer blogs were read through search extracts rather than a direct fetch.
- **Event limit.** The Zyrelyx Global AI Hackathon has no past winners yet: submissions close
  31 December 2026, judging runs 1-8 January 2027, and winners are announced 9 January 2027
  ([event page](https://zyrelyx-global-ai-hackathon.devpost.com/)). Everything below comes from
  comparable events and should be read as probability, not as a Zyrelyx judge's stated
  preference.
- **Noise.** Judging is human and noisy. A four-persona analysis of 400 projects placed only
  about 14% of them in the top tier, and its "systems engineer" persona was the lowest scorer on
  40-52% of projects (see the analysis below, labelled secondary). Treat the patterns as repeated
  signals, not laws.

## The events surveyed

| Event | When | Scale (as reported) | Top winners |
| --- | --- | --- | --- |
| [OpenAI Build Week](https://openai.devpost.com/) | Jul 2026 | nearly 47,000 builders from 186 countries; 8,000+ projects; $100K | Second Voice, veTriage, Echo Canvas, Mechanica (1st); Sentinel (2nd) |
| [Gemini 3 Hackathon](https://gemini3.devpost.com/) | Jan-Apr 2026 | more than 35,000 developers ([Devpost](https://info.devpost.com/customer-stories/google-hackathons-on-devpost)); 4,499 projects (*team-reported* in the [Globot README](https://github.com/Vector897/Globot)); $100K | Globot (Grand Prize), Aegis, Netra |
| [All Things Agentic](https://allthingsagentichackathon.devpost.com/) | Aug-Oct 2026 | 12,248 shown on the [event page](https://allthingsagentichackathon.devpost.com/updates/45669-the-moment-you-ve-long-awaited-winners-are-here); $180K; 16 winners | Plant Debugger (Grand Prize), Latch, UpRabbit, EIR |
| [GitLab AI Hackathon](https://about.gitlab.com/blog/gitlab-ai-hackathon-2026-meet-the-winners/) | Feb-Mar 2026 | nearly 7,000 developers; 600+ agents; 19 judges; $65K | LORE (Grand Prize), Gitdefender, GraphDev, Time-Traveler |
| [Anthropic "Built with Opus" events](https://claude.com/blog/meet-the-winners-of-built-with-opus-4-7-claude-code-hackathon) | 2026 | invited cohorts (an [organizer post](https://www.linkedin.com/posts/jason-bigman-a134a024_the-winners-of-the-built-with-opus-47-hackathon-activity-7456823272182009856-zOSP) says 500 invited from 20k applications for 4.7) | Medkit, Wrench Board, Maieutic, CrossBeam, Tekton |
| [AWS AI Agent Global Hackathon](https://aws-agent-hackathon.devpost.com/) | 2025 | 9,500+ builders from 127 countries (*organizer-reported*) | Ecolafaek, AegisAgent, Province |
| [Microsoft AI Agents Hackathon](https://microsoft.github.io/AI_Agents_Hackathon/winners/) | Apr 2025 | 18,000+ registered; 570 submissions | RiskWise (Best Overall), ModelProof, Apollo, Konveyor |
| [Agents in the Loop](https://agents-in-the-loop-2025.devpost.com/) | Aug 2025 | 105 participants; $4,500 | Raincheck, LoopAI, RainforceN8N, FleetAgents |
| [Deep Agents Hackathon](https://deep-agents-hackathon.devpost.com/) | Mar 2026 | in-person; 3-minute demos | criteria only: autonomy, idea, technical implementation, tool use, presentation (20% each) |
| [Hack the Bay](https://ai-by-the-bay-hackathon-26958.devpost.com/rules) | Nov 2025 | in-person; rubric only | production readiness, security, observability, verifiable reasoning, multi-agent and validation bonuses |
| [Biggest AI hackathons of 2024](https://info.devpost.com/customer-stories/ai-hackathons-on-devpost-2024) | 2024 | PartyRock 7,660; Google AI 15,587; Microsoft AI Classroom 3,706 | Parable Rhythm, Nested, ChatEDU |

Read across the years (*inference*): the 2024 winners were apps - a crime-thriller game, a
moving assistant, a tutor. The 2025-2026 winners are agents with tools, state and a workflow, and
the judging vocabulary moved with them: autonomy, tool use, state and memory, guardrails. That is
the same vocabulary the Zyrelyx rubric uses.

---

## 1. What winning AI-agent entries have in common

Across the winner lists above, the same eight things keep appearing. They are ordered roughly by
how often they decide the outcome.

### 1.1 A one-sentence identity a judge can repeat to another judge

Winners are describable in a sentence that contains a user and an action: "practice on AI
patients before real ones" (Medkit), "diagnose a circuit board by probing the right pad" (Wrench
Board), "explain before you code" (Maieutic), "a vet clinic's phone triage" (veTriage), "see your
Vietnamese tones" (Dấu), "scan MCP servers for security holes before you ship" (Sentinel).

- Devpost's own judge interviews put it as "clearly considering the judging criteria" and
  balancing across them rather than over-indexing on one
  ([Devpost, *How to win a hackathon: advice from 5 judges*](https://info.devpost.com/blog/hackathon-judging-tips)).
- A judge who scored three hackathons in ten days describes the real memory test: when the panel
  reconvenes and someone asks "which one was the scheduling one", the projects with a one-line
  identity survive; projects with three features and no centre do not, "even when they are
  technically stronger than the winners"
  ([dev.to, *What judges actually score*](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)).

### 1.2 A demo that actually runs, end to end, on screen

This is the most consistently repeated differentiator, from judges and participants alike.

- The same judge: "Whether the demo ran ... is the single largest score differentiator I saw. A
  working demo, live ... beats a more ambitious project shown as slides almost every time"
  ([dev.to](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)).
- Devpost's demo-video guide: get the app on screen **within the first 10 seconds**, say what it
  is and who it is for within 30, prove it works, and use realistic data
  ([Devpost](https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video)).
- Hack the Bay asked for "demo video (<=3 min) or live demo hitting the happy path + 1 failure
  path", an observability proof and a post-mortem note
  ([rules](https://ai-by-the-bay-hackathon-26958.devpost.com/rules)).
- All Things Agentic's organizer tips: "show your agent doing something, not just talking"
  ([event page](https://allthingsagentichackathon.devpost.com/)).
- A participant who did not place at All Things Agentic, after studying all 16 winners: the
  winners "ran a task live, with no cuts, before showing the numbers"
  ([Carson Rodrigues](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic)).

### 1.3 The builder owns the problem

Across Anthropic's 2026 "Built with Opus" events, the winners include a physician-turned-engineer
(Medkit), a former microsoldering technician (Wrench Board), a teacher (Maieutic), an attorney
(CrossBeam) and a carpenter (MaestrIA)
([Anthropic winners, Opus 4.7](https://claude.com/blog/meet-the-winners-of-built-with-opus-4-7-claude-code-hackathon);
[Opus 4.6](https://claude.com/blog/meet-the-winners-of-our-built-with-opus-4-6-claude-code-hackathon);
[EdTech Innovation Hub recap](https://www.edtechinnovationhub.com/news/a-doctor-a-carpenter-and-a-teacher-win-anthropics-global-opus-47-hackathon)).
OpenAI's Build Week winners include a 61-year-old veterinarian with no coding background whose
triage tool is already being piloted in her clinic, a Cairo cardiologist building between
hospital shifts, and a solo builder whose relative lived with a speech disorder
([OpenAI](https://developers.openai.com/blog/build-week-winners)).

An organizer puts the test sharply: "if you can name a real person who would use this next week,
you have a problem. If you can only describe 'users', you have a category"
([Socia](https://socia.ae/blog/how-to-win-your-first-hackathon)).

### 1.4 A legible architecture: roles, state, tools, one diagram

Winners can draw their system. Globot is a five-agent reasoning engine with a human approval
gate ([README](https://github.com/Vector897/Globot)). LORE is eight agents behind a router with
loop prevention, a dashboard and 43 tests
([GitLab](https://about.gitlab.com/blog/gitlab-ai-hackathon-2026-meet-the-winners/)). Apollo is a
coordinator plus two expert agents, a state machine and a vector memory
([Microsoft](https://microsoft.github.io/AI_Agents_Hackathon/winners/)). The Zyrelyx rubric puts
35% on exactly this
([overview](https://zyrelyx-global-ai-hackathon.devpost.com/)).

The lesson is not "more agents". The Zerve analysis of 400 projects found the opposite: the
winning tension is usability vs complexity, and winners resolve it by cutting features on
purpose (*secondary analysis*,
[Zerve/Substack](https://michiyamamoto.substack.com/p/the-sacrifice-equation-why-86-of)).

### 1.5 A deterministic core with the model constrained at the edges

This is the most transferable technical pattern, and the one closest to Crosscheck.

- **Sentinel** (2nd, OpenAI Build Week): "Constraining a model is harder than prompting one. Most
  of my work wasn't prompt engineering. It was building schema checks, rules against citing code
  that doesn't exist, and probe templates [the model] can parameterize but never write."
- **Echo Canvas** (1st, OpenAI Build Week): "AI is most reliable as a constrained authoring and
  explanation layer, not as a replacement for geometry or real-time DSP."
- **Dấu** (2nd, OpenAI Build Week): "one of Robert's most important technical decisions was
  deciding what AI should not do" - deterministic signal processing evaluates the tone, the model
  coaches.
- **Pulse** (2nd): "deterministic, auditable code tracks the resuscitation workflow and asks the
  team to confirm when the evidence is unclear."
- **Globot** (Grand Prize, Gemini 3): every recommendation passes a human approval gate, and the
  default demo uses mock data, stated plainly
  ([README](https://github.com/Vector897/Globot)).

All five are from the [OpenAI winners post](https://developers.openai.com/blog/build-week-winners)
except Globot.

### 1.6 Evidence a judge can inspect

Judges repeatedly say they grade evidence, not polish. A SANS hackathon judge: "I did not want to
grade on polish. I wanted to grade on evidence", and the demo video is "the least trustworthy
artifact in the package"
([Kenneth Hartman](https://kennethghartman.com/blog/judging-find-evil-with-an-ai-panel)).
April Guo (Anthropic), judging GitLab's hackathon, on LORE's 43 tests: "This feels like a product, not a hackathon project"
([GitLab](https://about.gitlab.com/blog/gitlab-ai-hackathon-2026-meet-the-winners/)). A Devpost
judge names "ambiguity" and "projects that lack detail and code" as red flags - a slick homepage
with a thin GitHub is worse than a plain one with substance
([Devpost](https://info.devpost.com/blog/hackathon-judging-tips)).

### 1.7 Scope discipline: one journey, everything else cut

Socia's organizers describe the habit that separates winning teams most clearly: write one user's
journey as five to seven steps, then treat every feature outside that line as a feature to cut
([Socia](https://socia.ae/blog/how-to-win-your-first-hackathon)). The judge writing on dev.to
scored narrow projects higher "consistently, and so did every other judge I compared notes with"
([dev.to](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)).
A participant's post-mortem of three rejections reaches the same conclusion: "a smaller idea,
finished properly" ([fikarnot](https://fikarnot.online/Encyc/2026/10/24/ai-hackathons-lessons.html)).

### 1.8 Story first, honesty second, polish third

- **Story.** Socia calls the pitch "the multiplier on all four" criteria, "because the judges only
  score what they understood"
  ([Socia](https://socia.ae/blog/how-to-win-your-first-hackathon)). A Devpost judge:
  "Presentation and storytelling matters and it can be a huge part of your success"
  ([Devpost](https://info.devpost.com/blog/hackathon-judging-tips)).
- **Honesty.** The dev.to judge: admitting a limitation "raised scores in my sheets"; teams that
  say nothing breaks "lose credibility instantly". A participant's post-mortem: "saying here's
  where this breaks makes you look stronger, not weaker"
  ([fikarnot](https://fikarnot.online/Encyc/2026/10/24/ai-hackathons-lessons.html)).
- **Polish.** Necessary for legibility, not a substitute: "Polish beyond legibility" did not move
  the dev.to judge's score. "AI slop" - the same purple gradients, rounded cards and placeholder
  copy - registers as generic in the first two seconds
  ([Socia](https://socia.ae/blog/how-to-win-your-first-hackathon)).

### The five dimensions, ranked

| Dimension | What the winners do | How much it decided the outcome |
| --- | --- | --- |
| Demo quality | A live, unedited, end-to-end run; app on screen in seconds; one failure path | **Highest.** It gates every other criterion. |
| Story | One named person, often the builder's own domain; a journey, not a feature list | **High.** It is how judges remember and defend you. |
| Technical depth | One deep mechanism (protocol, verifier, constraint, state machine), not many features | **High but rarely the differentiator.** Most finalists have it. |
| Novelty | A named pattern or a new combination; not a framework wrapper | **Medium.** It gets you the second look; the demo gets you the win. |
| Real users | Domain expertise, a pilot, or a named person who would use it next week; not necessarily paying customers | **Medium-high.** It is the credibility multiplier. |

---

## 2. What strong finalists that lose usually lack

No organizer publishes "why this lost" feedback, so this section mixes judge statements,
participant post-mortems and inference. Each row says which.

| # | What they lack | Evidence | Evidence type |
| --- | --- | --- | --- |
| 1 | **A repeatable one-liner** | Judges describe the panel memory test: "which one was the scheduling one". Three features and no centre lose to one clear identity | Judge-stated ([dev.to](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)) |
| 2 | **A demo that runs** (rather than a tour, slides or a video of UI) | "Whether the demo ran" is the largest differentiator; a polished video can hide failures and judges know it | Judge-stated ([dev.to](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l); [Hartman](https://kennethghartman.com/blog/judging-find-evil-with-an-ai-panel)) |
| 3 | **A person in the first 15 seconds** | After not placing: "My video also opened on a number, not a person. It was a research talk. The winners opened on someone with a problem" | Participant-reported ([Carson](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic)) |
| 4 | **Coverage of the brief's explicit nouns** | Same post-mortem: the track brief named seven cloud services; the winner wired all seven, this team used three and marked one "partial" | Participant-reported ([Carson](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic)) |
| 5 | **A result big enough to be a result** | "One event is not a result. My headline number was one silent failure out of 21 ... Winners showed big counts or physical results: tens of thousands of rows checked, over a thousand tests, a real pull request opened" | Participant-reported ([Carson](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic)) |
| 6 | **Finished submission artifacts** | The same team wrote a blog and a social post as drafts and never published them - "a draft earns nothing". A Devpost judge: "surprising to see how many submissions did not fulfill the basic requirements" | Participant + judge ([Carson](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic); [Devpost](https://info.devpost.com/blog/hackathon-judging-tips)) |
| 7 | **Substance under the polish** | "The video intro looked really cool ... but when you dug into the project or their GitHub, it was a lot lighter on code" | Judge-stated ([Devpost](https://info.devpost.com/blog/hackathon-judging-tips)) |
| 8 | **Balance across criteria, or a non-polarizing idea** | "The one that really negatively impacts the score is when they over-indexed on one particular criteria at the detriment of the rest of their submission". The 400-project analysis names four losing archetypes: Universal Rejection, Polarized Reception, Overreached Ambition, Demo Trap | Judge-stated + secondary analysis ([Devpost](https://info.devpost.com/blog/hackathon-judging-tips); [Zerve](https://michiyamamoto.substack.com/p/the-sacrifice-equation-why-86-of)) |
| 9 | **A production path and a "who pays" answer** | Judges ask who this is for specifically and what breaks first at scale; an organizer lists feasibility (who pays, where data comes from, what happens at 1,000 users) as one of four things judges weigh | Judge/organizer-stated ([dev.to](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l); [Socia](https://socia.ae/blog/how-to-win-your-first-hackathon)) |

**The common thread (inference):** losing finalists are usually not worse technically. They are
harder to **repeat**, harder to **believe**, or harder to **finish**. A judge who cannot summarize
your project to another judge cannot advocate for it in the deliberation room - and deliberation
is where the prize is decided.

---

## 3. Which gaps apply to Crosscheck

Crosscheck's current position, from the repository and the submission draft:

- the protocol, event log, sandboxed tools, typed agent contracts, adjudication, receipts, resume,
  MCP server and SDK are real (`README.md`, `docs/ARCHITECTURE.md`);
- 406 tests at 93% line coverage, mutation testing, a benchmark and a load test (`README.md`);
- a live console, a landing page, a 73-second demo, a 1:41 walkthrough (`docs/demo/`);
- **no public repository and no hosted video yet** - both are `[TO CONFIRM]` in
  `submission/SUBMISSION.md`;
- the recorded demo runs the **offline policy**, not a hosted model
  (`README.md` "Known limitations", `docs/JUDGE_PACK.md`);
- the live URL runs only while the review sandbox runs (`README.md`).

### 3.1 Scorecard

| Winning pattern | Crosscheck today | Gap | Risk |
| --- | --- | --- | --- |
| One-sentence identity | "Proof-carrying answers from a multi-agent protocol"; the better line is already in the judge pack: "the model can be wrong, the protocol is what's right" | Accurate but abstract for a non-technical judge | Medium |
| Demo runs end to end | Console, CLI, two videos, live URL | It runs, but no model is on screen | High |
| Builder owns the problem | Named user is "a data analyst who must defend a number" (`docs/PRODUCT_SPEC.md`) | No real user, quote or external dataset; the user is a persona | High |
| Legible architecture | Protocol, four roles, event log, six ADRs | Dense; needs a 2-3 minute read before it makes sense | Medium |
| Constrained model | Model gateway is a boundary; offline policy when unset; scripted-gateway test | The constraint is invisible because the model is absent | High |
| Inspectable evidence | 406 tests, 93% coverage, mutation testing, benchmark, load test | None - this is above most winners' evidence | Low |
| Scope discipline | One protocol, one demo domain, two dataset packs | Broad surface (MCP, SDK, uploads, docs) could dilute the story | Low-medium |
| Honest limits | "Known limitations" and "What this cannot catch" | None - a strength; judges reward it | Low |
| Finished submission | Repo and video `[TO CONFIRM]`; live URL sandbox-bound | Required deliverables are missing | **Critical** |
| Production path | Docker, auth, metrics, retention, SDK, MCP | Single-user, no connectors, no external users | Medium |

### 3.2 The critical gap: the submission is not yet submittable

This is not a matter of taste. The Zyrelyx overview requires a **technical walkthrough video** and
**source code / repository access**
([event page](https://zyrelyx-global-ai-hackathon.devpost.com/)). The rules, as quoted in
`docs/challenge-brief.md`, say entries "missing required links, repositories, or media after the
deadline may be disqualified"
([rules](https://zyrelyx-global-ai-hackathon.devpost.com/rules)), and the event's Devpost
resources ask for a public repo and a public-or-unlisted YouTube/Vimeo video (quoted in
`docs/challenge-brief.md`).

The mechanism matters: on Devpost, judges score each criterion 1-5 stars and there is no other
feedback channel
([Devpost help](https://help.devpost.com/article/103-how-to-judge-an-online-hackathon)). On an
event with thousands of entries, the video is often the only thing a judge sees
([Devpost demo guide](https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video)).
An entry with no video and no repo is not a strong finalist; it may not be an entry.

### 3.3 The model gap is real but narrower than it looks

The project's own first judge iteration objected: "The agents are not actually model-powered in
the demo - where is the AI?" (`docs/JUDGES.md`). The same objection appears across the winner
evidence in a softer form: winners show a **model doing something and being constrained**
(Sentinel, Echo Canvas, Dấu, Pulse), not a model-free workflow.

But note the counter-evidence. Globot won the Gemini 3 Grand Prize with **mock data by default**
and a **human approval gate**, because the operator journey, the map and the demo were legible
([README](https://github.com/Vector897/Globot)). The point is not "use a frontier model for
everything". The point is that a judge must see the AI part happen, and see the system around it
control the AI. Crosscheck has the control half; the visible model half is missing.

### 3.4 The story gap: no person, no stakes

The winner pattern is a person with a problem. Crosscheck's pitch opens with a protocol. The
strongest human framing already exists in the repo - a number about to go into a board deck, wrong
by $18,069.05 - but the submission and the demo lead with architecture.

This matters more at Zyrelyx than at a developer-tools event: the listed judges are a McKinsey
associate partner, an AI product manager/researcher and an AI product leader
([event page](https://zyrelyx-global-ai-hackathon.devpost.com/)), and 25% of the score is
"Real-World Utility & Scalability". The overview also promises an independent panel of "senior
engineers, AI researchers, and technical leaders" - so the winning entry has to satisfy both a
technical reader and a product reader.

### 3.5 The cautionary comparable

The closest project I found to Crosscheck's category is **Attest Fleet**, a multi-agent support
fleet with an auditor that checks each agent's "done" claim against the record, 40 test tickets,
and a published silent-failure rate. It did **not** place among 16 winners at All Things Agentic
(about 12,000 participants). Its author's post-mortem lists the gaps above (brief nouns, one event
as a result, unfinished posts, video opening on a number, no live uncut task). This is a single
anecdote, not a trend, but it argues that "verification of agent claims" is not self-evidently
compelling: it has to be shown as a product moment
([Carson Rodrigues](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic)).

### 3.6 Gaps that do NOT apply

Depth, tests, documentation, honest limits and a working deployment are not Crosscheck's problems.
In the 2026 fields, 406 tests and mutation testing would be well above the typical entry -
GitLab's grand prize entry was praised for 43 tests. More engineering is not the marginal move.

Also low priority: the same-author verification method. It is a real epistemic limit, but the
repo already states it plainly and backs it with a construction-known oracle, a second SQL
engine and mutation testing (`README.md`). Honesty about it scores better than another feature
that hides it.

---

## 4. Five concrete, high-leverage changes

Ordered by leverage. Each one names the evidence it rests on and the rubric it moves.

### 4.1 Make the submission complete and durable (do this first)

**Do it.**
- Push the repository to a public GitHub repo (or a public mirror judges can open). The submission
  already has a `git bundle` and a push recipe (`submission/SUBMISSION.md`).
- Upload the 73-second demo and the 1:41 walkthrough to YouTube or Vimeo, unlisted allowed.
- Replace both `[TO CONFIRM]` placeholders in `submission/SUBMISSION.md` and in the Devpost form.
- Point "Try it out" at a **statically hosted landing page**: it replays a real run from
  `web/assets/demo-run.json` and needs no backend. Keep the live console as the secondary link,
  labelled as running while the sandbox is up.
- Add a QR code to the static replay and a one-command Docker line.

**Why.** Devpost judges score from the submission page with 1-5 stars and no comments
([Devpost help](https://help.devpost.com/article/103-how-to-judge-an-online-hackathon)); the
video is often the only artifact they see
([Devpost demo guide](https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video)).
Zyrelyx requires the repo and the walkthrough video
([event page](https://zyrelyx-global-ai-hackathon.devpost.com/)). A published post beats a draft
([Carson](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic)).

**Rubric.** It protects all four criteria. Without it, none of them are scored.

### 4.2 Put a real model on screen - and show the protocol constraining it

**Do it.**
- Get any OpenAI-compatible key and record a run where the model plans, writes SQL, is wrong, is
  challenged, reads the ruling and retries. That is the hero run.
- Record two failure moments: a schema-invalid output repaired once, and a `model.fallback` event
  when the endpoint fails.
- Keep the offline run as the second half: "same protocol, no model, 8-11 ms". Label each run
  truthfully.
- If no key can be obtained, show the scripted gateway on screen and label it as a scripted model.
  Do not imply a model ran.

**Why.** "Where is the AI?" is the first objection the project itself recorded (`docs/JUDGES.md`).
Winners show models being constrained, not hidden
([OpenAI](https://developers.openai.com/blog/build-week-winners)). A deterministic-policy demo is
a demo that runs, but it is not an agent demo.

**Rubric.** Innovation 25% and Demo 15%.

### 4.3 Re-cut the demo around one analyst and one number

**Do it.**
- 15 s: a person and a stake. "This number is going into a board deck. It is wrong by $18,069.05."
- 60 s: the run - wrong number, challenge, ruling, retry, correct number.
- 15 s: the receipt verifying.
- Get the app on screen by 0:10. One unedited run. Use the existing captions and transcripts.
- Keep the 1:41 walkthrough for judges who want the protocol.

**Why.** Devpost's 10-second and 30-second rules
([Devpost](https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video)). "My video
opened on a number, not a person" ([Carson](https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic)).
Pitch the journey, not the features ([Socia](https://socia.ae/blog/how-to-win-your-first-hackathon)).
Say what it is in the first sentence
([dev.to](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)).

**Rubric.** Demo 15% (which gates the rest) and Utility 25%.

### 4.4 Make the receipt the wow moment

**Do it.** Thirty unedited seconds:
1. `crosscheck verify receipt.json` - the PASS lines on screen.
2. Tamper with one byte (or point the verifier at a different dataset) - show the FAIL.
3. `crosscheck verify-chain` - the event log re-checked.
4. End on the receipt as the closing image, with a one-line command a judge can run.

**Why.** It is the one moment a chat wrapper cannot copy, and it is the difference between "agents
agreed" and "the answer was reproduced". Judges grade evidence over polish
([Hartman](https://kennethghartman.com/blog/judging-find-evil-with-an-ai-panel)); tests made a
GitLab winner feel "like a product"
([GitLab](https://about.gitlab.com/blog/gitlab-ai-hackathon-2026-meet-the-winners/)). It also
reframes the same-author-method objection: the artifact, not the claim, is the star.

**Rubric.** Architecture 35% and Innovation 25%.

### 4.5 Add one external proof point and rebalance toward Utility

**Do it.**
- Run Crosscheck on one real dataset a judge can recognize (a public SQLite or CSV warehouse) and
  show the same hazard being caught, or interview one working analyst and quote them.
- Add one "who pays" sentence: an analyst team, a data platform, or a regulated reporting team.
- Cut the test count and mutation detail from the 90-second cut to one card. Keep them in the
  walkthrough and the judge pack.
- Update the Devpost write-up so each of the four Zyrelyx criteria has one link to its best
  evidence (`docs/JUDGE_PACK.md` already has the map).

**Why.** The listed Zyrelyx judges are business/product people
([event page](https://zyrelyx-global-ai-hackathon.devpost.com/)) and Utility is 25%. Real user
research and a specific "who is this for" are what judges reward
([Devpost](https://info.devpost.com/blog/hackathon-judging-tips);
[Socia](https://socia.ae/blog/how-to-win-your-first-hackathon)), and over-indexing on one
criterion is a named failure mode. Architecture is already Crosscheck's strongest criterion; the
marginal point is in the other three.

**Rubric.** Utility 25% and Innovation 25%.

### What not to do

- Do not add more tests, features or docs before the submission links exist.
- Do not hide the offline policy or the same-author method. Honest limits raised judges' scores
  ([dev.to](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)).
- Do not claim EU AI Act compliance. The repo already refuses to, correctly
  (`README.md`).
- Do not pitch a framework. The winners are products or protocols with a job, not platforms
  ([Devpost judges](https://info.devpost.com/blog/hackathon-judging-tips)).

### Rubric map

| Zyrelyx criterion (weight) | Crosscheck's current evidence | The remaining gap | Addressed by |
| --- | --- | --- | --- |
| Architecture & Engineering Depth (35%) | Protocol invariants, event sourcing, sandboxed tools, typed contracts, resume, 406 tests, mutation testing | A judge must read the repo to see it | 4.4 (show it on screen) |
| Innovation & Originality (25%) | Cross-examination protocol; receipt proves the correction; different-method rule | The novelty is explained in prose, not witnessed | 4.2, 4.4 |
| Real-World Utility & Scalability (25%) | Named user, metric packs, uploads, MCP, SDK, measured performance | No external user or real dataset; "who pays" is thin | 4.5 |
| Execution & Demo Clarity (15%) | Live console, landing page, two videos, Docker one-liner | No hosted video; no real-model run; demo opens on architecture | 4.1, 4.2, 4.3 |

---

## Sources

All accessed 2026-12-23 unless noted. Everything below was consulted; inline links in the body
point to the source for each claim. Devpost pages were read through the `r.jina.ai` reader or
search extracts because Devpost returns 403 to plain fetchers.

**Zyrelyx**

- Zyrelyx Global AI Hackathon overview (rubric, judges, required deliverables):
  https://zyrelyx-global-ai-hackathon.devpost.com/
- Zyrelyx rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules (Cloudflare-blocked on
  2026-12-23; rule text is quoted from `docs/challenge-brief.md`, compiled 2026-12-22)

**Official winner lists and event pages**

- OpenAI Build Week winners: https://developers.openai.com/blog/build-week-winners
- OpenAI Build Week winner update: https://openai.devpost.com/updates/45225-and-the-winner-is
- OpenAI Build Week event: https://openai.devpost.com/
- HackWinnerDB, OpenAI Build Week (participant count): https://hackwinnerdb.netlify.app/hackathons/openai-build-week
- Gemini 3 Hackathon winners update:
  https://gemini3.devpost.com/updates/40729-the-moment-you-ve-been-waiting-so-patiently-for
- Gemini 3 Hackathon event: https://gemini3.devpost.com/
- Globot repository and README: https://github.com/Vector897/Globot
- All Things Agentic Hackathon: https://allthingsagentichackathon.devpost.com/
- All Things Agentic winners:
  https://allthingsagentichackathon.devpost.com/updates/45669-the-moment-you-ve-long-awaited-winners-are-here
- GitLab AI Hackathon 2026 winners (with judge quotes):
  https://about.gitlab.com/blog/gitlab-ai-hackathon-2026-meet-the-winners/
- AWS AI Agent Global Hackathon winners:
  https://aws-agent-hackathon.devpost.com/updates/38140-congratulations-to-the-winners-of-the-aws-ai-agent-global-hackathon
- AWS AI Agent Global Hackathon event: https://aws-agent-hackathon.devpost.com/
- Marie Carlton (AWS), re:Invent organizer post (9,500+ builders, 127 countries):
  https://www.linkedin.com/posts/marie-carlton_aws-ai-aiagents-activity-7402066414859378688-Vqvu
- Microsoft AI Agents Hackathon winners: https://microsoft.github.io/AI_Agents_Hackathon/winners/
- Agents in the Loop Hackathon: https://agents-in-the-loop-2025.devpost.com/
- AI Valley, Agents in the Loop project gallery:
  https://www.aivalley.io/events/agents-in-the-loop/projects
- Deep Agents Hackathon (criteria): https://deep-agents-hackathon.devpost.com/
- Hack the Bay rules and rubric: https://ai-by-the-bay-hackathon-26958.devpost.com/rules
- Anthropic, Built with Opus 4.7 winners:
  https://claude.com/blog/meet-the-winners-of-built-with-opus-4-7-claude-code-hackathon
- Anthropic, Built with Opus 4.6 winners:
  https://claude.com/blog/meet-the-winners-of-our-built-with-opus-4-6-claude-code-hackathon
- Anthropic, Opus 4.8 Build Day winners:
  https://website.claude.com/blog/meet-the-winners-of-our-claude-opus-4-8-build-day-hackathon
- EdTech Innovation Hub, Anthropic Opus 4.7 winner summary:
  https://www.edtechinnovationhub.com/news/a-doctor-a-carpenter-and-a-teacher-win-anthropics-global-opus-47-hackathon
- Devpost, biggest AI hackathons of 2024:
  https://info.devpost.com/customer-stories/ai-hackathons-on-devpost-2024
- Devpost, Google hackathons customer story:
  https://info.devpost.com/customer-stories/google-hackathons-on-devpost

**Official guidance from Devpost**

- How to win a hackathon: advice from 5 seasoned judges:
  https://info.devpost.com/blog/hackathon-judging-tips
- How to make a winning hackathon demo video:
  https://info.devpost.com/blog/6-tips-for-making-a-hackathon-demo-video
- Understanding hackathon submission and judging criteria:
  https://info.devpost.com/blog/understanding-hackathon-submission-and-judging-criteria
- How to judge an online hackathon (1-5 stars, no other feedback channel):
  https://help.devpost.com/article/103-how-to-judge-an-online-hackathon

**Judges and participants writing about the craft**

- Magomed Kurbaitaev, "What judges actually score: notes from a year of hackathon judging"
  (dev.to): https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l
- Carson Rodrigues, "My agents said 'done' when it wasn't... It didn't place" (All Things
  Agentic post-mortem): https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic
- Kenneth G. Hartman, "Judging a hackathon with a panel of AI agents" (SANS judge):
  https://kennethghartman.com/blog/judging-find-evil-with-an-ai-panel
- Socia, "How to win a hackathon in the age of AI when nobody writes code anymore":
  https://socia.ae/blog/how-to-win-your-first-hackathon
- Sahil Sharma, "AI hackathons: why I lost three times and what I learned" (fikarnot):
  https://fikarnot.online/Encyc/2026/10/24/ai-hackathons-lessons.html

**Secondary analyses and guides**

- Michi Yamamoto, "The Sacrifice Equation: why 86% of hackathon projects lose before they're
  built" (400-project persona analysis; secondary):
  https://michiyamamoto.substack.com/p/the-sacrifice-equation-why-86-of
- Tensorhack, "What Devpost winners build" (secondary roundup):
  https://tensorhack.com/guides/devpost-winner-patterns
- Hackathon Starter Pack, "Judging insider: what judges actually think during your presentation"
  (community guide): https://udaysharmadev.github.io/Hackathon-Starter-Pack-Complete-Guide-Roadmap/20-judging-insider
- SplxAI, "OpenAI used Agentic Radar to judge Europe's largest AI hackathon" (agent-security
  analysis): https://splx.ai/blog/openai-aitinkerers-hackathon-agentic-radar-insights

**Project files cited (internal evidence, not external sources)**

- `README.md` - protocol summary, engineering quality, known limitations
- `submission/SUBMISSION.md` - `[TO CONFIRM]` repo and video links
- `docs/JUDGE_PACK.md` - rubric map, honest limits
- `docs/JUDGES.md` - judge iterations, including "where is the AI?"
- `docs/challenge-brief.md` - Zyrelyx rules, rubric and judges
- `docs/research/past-winners.md` - companion winner profiles (2026-12-22)
