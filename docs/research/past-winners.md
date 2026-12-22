# Past winners of comparable AI-agent hackathons (2024–2026)

Research compiled 2026-12-22 for the Zyrelyx Global AI Hackathon.

## Method

- **Question.** Which projects won AI/agent hackathons from 2024–2026, especially Devpost
  events run by OpenAI, Anthropic, Google, AWS, MongoDB/LangChain and Adaption Labs, and what
  can be learned from their submissions?
- **Selection.** I searched for agent and multi-agent-orchestration winners first, then filled
  gaps by ecosystem (Anthropic, Google/GitLab/MongoDB, AWS, Adaption). The ten detailed entries
  below were chosen because at least the award, the project idea and some technical detail are
  publicly documented.
- **Verification rules.** Every claim comes from a public page listed under Sources. Where a
  field (demo length, judge comments, stack) is not documented, it says **unverified** rather
  than being inferred. Self-reported claims from team members' LinkedIn posts are labelled
  **team-reported**. Organizer citations are labelled separately from judge comments, because
  most Devpost hackathons do not publish judge comments at all.
- **Known limits.** Devpost blocks direct fetching of individual project pages in this
  environment (HTTP 403), so some project pages were read through search-engine extracts.
  Those entries rely on the page text returned by search plus the event gallery's structured
  data. A few events publish only a gallery with one-line descriptions; those are listed under
  "Other verified winners with thin public detail" instead of being padded out.
- **Scope note on Zyrelyx itself.** The Zyrelyx Global AI Hackathon has **no published past
  winners yet**. Its submission window is 1–31 December 2026, judging runs 1–8 January 2027,
  and winners are announced 9 January 2027. There is therefore no previous Zyrelyx winner to
  analyze, and nothing below should be read as a Zyrelyx judge's preference.

## Winners

### 1. Claude Cortex

- **Event / result:** Anthropic x USC Claude Hackathon, 1st place ($2,500 in Anthropic API
  credits), May 2025.
- **Link:** https://devpost.com/software/claude-cortex
- **Team:** Daniel Gao, Vishnu Kadaba, Shubhayan Srivastava.

**Idea.** A "secure multi-agent reasoning engine for high-stakes decisions". A master planning
agent reads a scenario (for example, "reduce operational costs by 20%") and dynamically spawns
task-specific agents: Spend Analysis, Optimization, Forecasting, Workforce Impact. The agents
run concurrently, then a moderator agent synthesizes their outputs into one recommendation.
A "Secure Mode" routes all Claude calls through AWS Bedrock, and some agents can act on live
websites through `browser-use`.

**Problem framing.** The team argues that for high-stakes decisions one LLM answer is not
enough: users want diverse expert reasoning, risk analysis, ethical reflection and
alternatives. Today people simulate that by prompting Claude several times by hand, which is
"slow, subjective, and inconsistent". The product is framed as an expert decision panel, not a
chat interface.

**Tech stack.** Next.js + TailwindCSS frontend; FastAPI backend; LangGraph (on LangChain) for
agent state and role-driven prompts; Claude via the Anthropic API, with optional Claude via
AWS Bedrock; `browser-use` for web actions; deployed on Vercel (frontend) and Railway (backend).

**Demo.** The submission gallery uses annotated screenshots rather than a video: Main
Dashboard, Tech Stack, Agent Flow Diagram, Sample Response Part 1 and Part 2. Video length:
**unverified**. Style: walk through one scenario, show the agent flow, then show the synthesized
answer.

**Write-up structure.** `The Problem` → `How It Works` (numbered flow with the concrete cost-cutting
example) → `Tech Stack` (frontend, backend, orchestration, LLM integration, browser actions,
deployment) → `Why It Matters`. Short, architecture-forward, with a diagram and screenshots.

**What judges praised.** **Unverified** — no judge comments are public. The only public signal
is the 1st-place award.

### 2. VRoom

- **Event / result:** Anthropic Hackathon (GT HackerHouse x CBC), Winner. The Devpost
  "Submitted to" line says "Winner Best Team"; the team's GitHub README says "1st in anthropic x
  gt hackerhouse hackathon". The exact prize tier is therefore **ambiguous** between sources.
- **Link:** https://devpost.com/software/vroom-cm18hl
- **Team:** Kai Wen Khoo, Nancy Nguyen.

**Idea.** A 3D room editor you control in plain English ("add a cozy reading chair by the
window", "make the lighting warmer"). A pipeline of seven specialized Claude agents turns the
request into Three.js scene changes in real time. Agents: InteriorDesigner, StyleDetective,
RoomEditor, VisionRoom, RoomAnalyzer, JsonFixer, AdvancedRoomEditor, plus ChangePlanner,
CodeAnalyzer, a RobustDiffApplicator for rollback and an AgentLogger.

**Problem framing.** The pitch is "imagine redesigning your room just by talking to it": the
agents are framed as a design team, where a designer proposes, a style detective enforces
consistency, an editor writes the code and QA agents validate it. The emphasis is on
coordinating specialists rather than one model doing everything.

**Tech stack.** React 18 + Three.js frontend; Node.js/Express backend; Anthropic Claude API for
all agents; Webpack/Babel; file-based persistence with version history.

**Demo.** **Unverified.** The write-up describes a split-screen chat + 3D canvas experience, but
no demo video length is recorded.

**Write-up structure.** `What it does` → `How we built it` (architecture diagram) → `Multi-Agent
System` (primary vs specialized agents) → `Agent Workflow` (numbered) → `Challenges` (including
"managing communication between 7 specialized agents without conflicts") → `Technical
Achievements` → `Built With`.

**What judges praised.** **Unverified** beyond the award. The write-up's own emphasis on
multi-agent coordination suggests that was the intended differentiator.

### 3. QED

- **Event / result:** Toronto Anthropic AI Hackathon, Reasoning Systems Track, Third Place
  (project submitted November 2025).
- **Link:** https://devpost.com/software/qed-1pmerw
- **Team:** David Park, Jaffar Keikei.

**Idea.** A multi-agent study coach that teaches problem-solving Socratically instead of giving
answers. Five Claude-powered agents: Decomposer (breaks a problem into reasoning steps),
Socratic Coach (four hint levels, never the answer until a genuine attempt), Critic (TA-style
feedback on logic), Planner (spaced-repetition schedule), Misconception Tracker (targeted
practice from error patterns). Bonus: Claude writes Manim code to render math animations.

**Problem framing.** "Students use AI to get answers, not to learn how to think." The agents
exist to enforce a pedagogy (never answer directly), which is a nice example of an agent role
carrying a product constraint.

**Tech stack.** Next.js, React, TypeScript, Flask microservice, Manim, LaTeX; Claude API for all
LLM calls, with swappable GPT-4 support.

**Demo.** **Unverified.**

**Write-up structure.** `Inspiration` → `What it does` → `How we built it with Claude` (per-agent
prompt design) → `Tech Stack`.

**What judges praised.** **Unverified** beyond the third-place track result.

### 4. TravelGenie AI-Agent

- **Event / result:** Global AI Agents League, Fetch.ai Innovation Lab Hackathon 2025,
  Fetch.ai Nexus Award winner, March 2025.
- **Link:** https://devpost.com/software/travelgenie-ai-agent
- **Team:** Rohit Kosamkar, Sapna Chavan.

**Idea.** A multi-agent travel planner. A supervisor agent parses the request, then registered
agents fetch route, weather, flights, attractions, restaurants and local events; a summary agent
turns the results into an itinerary dashboard.

**Problem framing.** Trip planning requires stitching many live data sources into one plan. The
team frames the solution as modular, reusable agents (each API wrapped as its own agent) with a
chat-to-dashboard experience.

**Tech stack.** React + Tailwind frontend; FastAPI backend; Fetch.ai `uAgents` framework;
agents deployed on Agentverse; Gemini 2.0 Flash + LangChain (ReAct) for intent classification
and orchestration; Amadeus, Google Maps, Google Places, Ticketmaster and OpenWeatherMap APIs.

**Demo.** **Unverified.** The product is a chat that resolves into a visual itinerary dashboard.

**Write-up structure.** `What it does` → `How we built it` → `Architecture` (numbered flow) →
`Challenges` (agent coordination, async sequencing) → `Accomplishments` (6+ agents deployed
publicly, reusable agent codebases).

**What judges praised.** **Unverified.** The award is named after the sponsor ecosystem
(Fetch.ai Nexus Award), which suggests the quality of agent-framework use mattered, but no
judge comment is published.

### 5. Pipeline Doctor

- **Event / result:** AI in Action (Google Cloud + MongoDB + GitLab, managed by Devpost),
  GitLab Track 1st place, $12,500, July 2025.
- **Link:** https://devpost.com/software/pipeline-doctor
- **Team:** Vani Chitkara.

**Idea.** An AI-powered GitLab CI/CD pipeline analyzer. It diagnoses failed jobs with Gemini,
finds similar past failures through MongoDB Atlas Vector Search, suggests fixes to
`.gitlab-ci.yml`, and automatically raises merge requests. It is packaged as a reusable
component in the GitLab CI/CD Catalog.

**Problem framing.** The creator describes it as "a response to my frustration with debugging
pipelines", aimed at saving developer time and reducing context switching. The framing is a
concrete operational bottleneck, not a general chatbot.

**Tech stack.** Gemini, MongoDB Atlas Vector Search, Google Cloud, GitLab CI/CD; Spring Boot
(per the creator's post tags); GitLab CI/CD Catalog component.

**Demo.** **Unverified** length. The event required a 3-minute public YouTube/Vimeo demo video
for all entries, so a 3-minute video is the format ceiling. Style: show a failing pipeline,
diagnosis, vector-search match, proposed fix and auto-created MR.

**Write-up structure.** **Unverified** in detail; the event required a write-up of which Google
Cloud tools and MongoDB/GitLab features were used, plus hosted project URL, open-source repo and
the 3-minute video.

**What judges praised.** **Unverified** beyond the 1st-place track result. The creator's public
summary emphasizes the end-to-end loop (diagnose → retrieve similar failures → fix → open MR)
and the reusable GitLab component.

### 6. AegisAgent

- **Event / result:** AWS AI Agent Global Hackathon, 2nd place ($9,000), announced at
  re:Invent 2025.
- **Link:** https://devpost.com/software/aegisagent-an-insurance-claim-app-fully-developed-by-kiro
- **Team:** Led by Greg Kleine; full roster not listed on the page.

**Idea.** An explainable multi-agent insurance-claim coverage review. An Evidence Curator
normalizes photos, invoices, FNOL forms and policy PDFs; a Policy Interpreter retrieves clauses
from a FAISS-indexed policy corpus; a Compliance Reviewer adversarially challenges assumptions
and asks for missing evidence; an Orchestrator runs debate rounds with a termination strategy.
If blocking objections appear, the system pauses and returns a resume packet. On consensus it
emits a decision packet: coverage stance, rationale, citations, resolved/unresolved objections,
KPIs, clarification checklist and a memo/email draft.

**Problem framing.** Claim evidence is scattered and reviewers juggle ambiguity under time
pressure. The team explicitly did not want a system that just answers "Is this covered?"; they
wanted it to show its work, surface uncertainty and ask for clarification instead of
hallucinating a confident answer.

**Tech stack.** AWS Kiro for development, Amazon Bedrock (Nova Pro for reasoning/vision, Titan
for embeddings), FAISS for policy retrieval, FastAPI, Docker, ECR, App Runner, Python. Built in
roughly five days after the event started.

**Demo.** **Unverified** length. The product is a web app: upload claim files, watch the agent
debate, download the decision packet.

**Write-up structure.** `Inspiration` → `What it does` (end-to-end numbered flow) → `How we built
it` (agents, orchestration, retrieval, plugins, guardrails, pause/resume, packaging) →
`Challenges` (time, newness of AgentCore, lack of real data) → `Built With` → `Submitted to`.
This is one of the more architecture-complete write-ups in the set.

**What judges praised.** No judge comment is published. The organizer's re:Invent announcement
cited "a scalable multi-agent approach to insurance claim reviews leveraging Kiro that
showcases the power of pragmatic AI" (organizer citation, not a judge quote).

### 7. AI-driven multi-agent fraud alert triage system

- **Event / result:** AWS AI Agent Global Hackathon, Best Amazon Bedrock AgentCore
  Implementation ($3,000), October 2025.
- **Link:** https://devpost.com/software/ai-driven-multi-agent-fraud-alert-triage-system
- **Team:** Kaushik Dey, Saurav Jalan, Mridhula Sridhar.

**Idea.** A three-agent fraud-alert pipeline on AgentCore: a Triage agent scores alerts (allowlist
and history checks plus rule-based and LLM assessment) and decides dismiss / review / escalate;
an Investigation agent does entity-level analytics (cross-account links, velocity, fund flow) and
classifies the fraud typology; a Report agent compiles a Suspicious Activity Report into S3. A
React analyst UI feeds corrections back into the allowlists.

**Problem framing.** Traditional fraud monitoring produces thousands of alerts and "over 90%
turn out to be false positives", overwhelming compliance teams. The framing starts from the
alert queue, not from raw transactions.

**Tech stack.** Amazon Bedrock AgentCore Runtime, Claude 3.5 Sonnet on Bedrock, Amazon Athena,
S3, ECR, API Gateway, React; agents deployed as containerized microservices.

**Demo.** **Unverified** length. Style would be an analyst-facing alert queue plus generated SAR.

**Write-up structure.** `Inspiration` → `What it does` → `How we built it` → `Challenges`
(balancing LLM reasoning with deterministic rules, structured JSON prompts, inter-agent
communication) → `Accomplishments` → lessons learned (multi-agent architectures improve
modularity, scalability and explainability) → `Built With`.

**What judges praised.** **Unverified** beyond the sponsor-track award. The team reports a
"60% reduction in false positives in pilot testing" — team-reported, not independently
verified.

### 8. PolyChart

- **Event / result:** Adaption Labs AutoScientist Challenge, Part 2, 1st place in Data &
  Visualization ($4,000), announced 18 August 2026.
- **Links:** https://carsonrodrigues.com/adaption-autoscientist (portfolio) and
  https://carsonrodrigues.com/blog/adaption-autoscientist-first-place (write-up)
- **Team:** Carson Rodrigues, solo.

**Idea.** A model that scores how much a chart lies. Given a chart and its underlying numbers, it
returns a signed, continuous "lie factor" (after Tufte's Lie Factor) rather than a yes/no label:
a truncated axis that turns a small rise into a cliff scores high, and the sign shows the
direction of distortion. It was submitted to all seven Part 2 categories with one shared LoRA.

**Problem framing.** "A chart can be true in every value and still misrepresent its result."
The problem is framed as claim verification against the plotted data, not image classification.

**Tech stack.** Adaption AutoScientist fine-tuning; a shared LoRA across seven category runs;
13 datasets; 200+ fine-tune jobs; published weights and datasets on Hugging Face and Kaggle; two
notebooks, live demos, and the client that drove the runs. Held-out score for the winning
category: 85.9.

**Demo.** Live demos plus Kaggle notebooks and a Kaggle writeup. Video length: **unverified**.
Style: artifact-rich and reproducible rather than a pure stage demo.

**Write-up structure.** Portfolio page: `Result` (with the organizer's citation) → `Entries`
(per-category scores and links) → datasets/weights → demos → research writeup. The blog post is a
narrative: challenge → what I built → what happened → what it means.

**What judges praised.** Adaption's citation, quoted by the winner: a model "designed to
determine whether claims made from charts are actually supported by the underlying data and to
detect misleading visual patterns." The winner's own read is that "the thing that counted most
was data nobody else had" (participant interpretation, not a judge statement).

### 9. Model Autopsy X

- **Event / result:** Adaption Labs + Dev Harbour 8-Hour AI/ML Hackathon, First Place and the
  $100 grand prize (win announced November 2026).
- **Link:** https://www.linkedin.com/posts/nishtha-saxena-aa1461411_engineering-failure-before-it-happens-winning-activity-7527103236579807232-mG69
- **Team:** Nishtha Saxena, solo.

**Idea.** A "model autopsy" tool that actively interrogates a trained model instead of scoring
it passively: adversarial stress mapping (synthetic covariate shift, Gaussian noise, structured
missingness), drift-to-attribution correlation with SHAP, and automated root-cause synthesis into a
failure diagnosis and remediation report.

**Problem framing.** "High validation accuracy often creates a false sense of security. Models
rarely fail due to poor algorithms; they fail when real-world data breaks static test-set
assumptions." The shift is from passive metrics (accuracy, F1, AUROC) to forensic interrogation.

**Tech stack.** Python, Pandas, NumPy, SciPy, scikit-learn, SHAP; Qwen 3.5 2B fine-tuned with
SFT + LoRA on Adaption Labs; Streamlit + Plotly interface. All **team-reported** in the LinkedIn
post.

**Demo.** A Streamlit/Plotly app; video length **unverified**. Built and deployed in eight hours.

**Write-up structure.** LinkedIn narrative: hook → "The Core Shift" → "Architectural Pillars" →
fine-tuning detail → technical stack → reflection. This is a post, not a full Devpost write-up.

**What judges praised.** **Unverified** beyond the first-place award. The organizer's judging
comments are not public.

### 10. SecondKey

- **Event / result:** Hackyard Build 2026 (24-hour hackathon at IIT Guwahati), 1st place overall
  and winner of the "Best Use of Adaption" track.
- **Link:** No project page found. Organizer case study: https://hackyard.org/business/adaption
- **Team:** Team Vana — Neel Jogani, Anuj Singh, Vinit Chaudhari, Ananya Singh.

**Idea.** A tool that finds AI-built apps leaking one user's private data to another. It needs a
small AI judge that runs on the team's own machine so scanned data never leaves it. They
hand-labelled 134 examples of leaked tables, expanded them to 1,030 training rows with Adaptive
Data, and fine-tuned a 3B Llama 3.2 LoRA across two AutoScientist runs.

**Problem framing.** Privacy leaks in AI-generated apps, with a privacy-preserving constraint on
the detector itself (on-device inference). The framing is a concrete failure mode with a clear
buyer.

**Tech stack.** Adaption Adaptive Data + AutoScientist; Llama 3.2 3B with LoRA; on-device
inference.

**Demo.** **Unverified** length; presented at a 24-hour in-person event.

**Write-up structure.** Organizer case study: partner → what we ran → numbers → the winner →
what the team built. Short and outcome-focused.

**What judges praised.** Hackyard says Adaption "reviewed the team's runs before naming them the
winner" and that SecondKey also took 1st place overall. No judge quote is published.

### Other verified winners with thin public detail

These are confirmed winners, but public documentation is too thin for the fields requested.
Listed so the ecosystem coverage is honest rather than padded.

- **DataGrid** (Deep Agents Hackathon, Top Overall Winner, Overmind Builders Prize, Best Use of
  Ghost) — https://devpost.com/software/datagrid. One-line description: standardizing patient
  information with safety verification for low- and middle-income institutions. Stack, demo and
  write-up: **unverified** (Devpost page returned 403).
- **AgentHive** (Deep Agents Hackathon winner) — visual multi-agent orchestration platform where
  agents collaborate, learn and execute in a shared environment with memory and observability.
  Details **unverified**.
- **pFMEA Agent** (Deep Agents Hackathon, Best Use of Kiro) —
  https://devpost.com/software/pfmea-agent. LangGraph pipeline: parse manufacturing procedure
  document → extract processes → generate pFMEA with hazard/risk assessment → store in PostgreSQL
  with vector search; Kiro for frontend. Stack listed: kiro, langchain, python, vercel. Demo:
  **unverified**.
- **Second Voice** (OpenAI Build Week, 1st Place, Apps for Your Life) —
  https://devpost.com/software/second-voice-uk1peq. Zero-training communication aid that turns
  unclear speech from people with dysarthria into clear, confirmable sentences using GPT-5.6, then
  speaks them aloud. Stack/demo/judge comments: **unverified**.
- **Drone Copilot** (Gemini Live Agent Challenge, Best of Live Agents) — Devpost project linked
  from the Devpost blog interview below (exact URL not re-verified). Voice-controlled drone using the Gemini Live API
  and Cloud Run; the builder describes a Jarvis-like interaction (talk to it, it flies and
  inspects), with warehouse inventory, infrastructure inspection and search-and-rescue as the
  real-world uses. It was demonstrated live at Google Next. Stack beyond Gemini Live + Cloud Run:
  **unverified**. Source: Devpost blog interview.

## Patterns that win

These are patterns shared by the winners above, mapped to the Zyrelyx rubric. They are
observations from public submissions, not judge statements.

1. **A named, legible multi-agent topology.** The winners can draw their system: planner +
   specialists + moderator (Claude Cortex), supervisor + API agents (TravelGenie), debate +
   orchestrator (AegisAgent), triage → investigation → report (fraud triage), pipeline stages
   (pFMEA Agent). The architecture is the pitch, which matches Zyrelyx's 35% architecture weight.
2. **Orchestration with real state, not a chain of prompts.** LangGraph (Claude Cortex, pFMEA),
   Strands/AgentCore (AWS winners), uAgents/Agentverse (TravelGenie), ADK (Google entries). The
   framework choice is visible in the write-up and gives judges something concrete to inspect.
3. **One domain workflow with artifacts and consequences.** Insurance claims and decision
   packets, fraud alerts and SARs, failing CI pipelines and merge requests, travel itineraries,
   tutoring sessions, leaked database tables. "Real-world utility" is demonstrated by the
   artifact the agent produces, not by a market-size slide.
4. **Explainability and auditability.** The strongest entries output structured evidence:
   AegisAgent's citations, objections, KPIs and memo; the fraud system's SAR; QED's critic
   feedback; PolyChart's signed score. Agents that can explain a decision beat agents that only
   make one.
5. **Guardrails and failure handling as a feature.** Secure Mode via Bedrock (Claude Cortex),
   adversarial reviewer agent and pause/resume (AegisAgent), JSON repair and rollback (VRoom),
   human approval gates (several AWS and Google entries). This is a differentiator because it is
   rare: SplxAI's scan of 40 agent projects at the OpenAI x AI Tinkerers hackathon found 98% of
   teams shipped with no protection beyond the LLM's built-in guardrails.
6. **Structured outputs and typed contracts.** Pydantic-style schemas, JSON decision packets,
   per-agent prompt contracts. Teams that do this can chain agents reliably and demo without
   improvising.
7. **A deployed, inspectable build.** Vercel/Railway (Claude Cortex), Cloud Run (Google
   entries), App Runner/ECR (AegisAgent), GitLab CI component (Pipeline Doctor), published
   weights and datasets (PolyChart). Zyrelyx explicitly requires a live or inspectable
   deployment, not a mockup.
8. **A write-up that reads like a technical document.** Problem → what it does → architecture
   diagram → how it was built → challenges → what was learned → stack. The best ones also admit
   what broke (agent coordination, missing data, new infrastructure).
9. **A demo that shows the agent acting end to end.** The events with strong demo norms cap
   videos at 3 minutes (AI in Action, Deep Agents) and reward a single scenario run to
   completion. Drone Copilot's live demo at Google Next is the extreme version: the system moves
   in the physical world while the builder talks to it.
10. **Narrow scope, memorable one-liner.** "A model that scores how much a chart lies", "the AI
    that watches your AIs", "the SSL for AI agents". Winners are explainable in one sentence and
    then deep underneath.

## Patterns that lose

No organizer publishes "why this lost" feedback, so these are weaker inferences from hackathon
rules, the security analysis cited above, and the shape of the winning entries. Treat them as
hypotheses, not verified judge reasoning.

1. **The single-prompt wrapper.** A chat UI over one model with no tools, state or workflow. The
   Zyrelyx rules explicitly exclude "basic prompt wrappers" and static mockups, and its rubric
   rewards orchestration logic.
2. **Agent count as a substitute for design.** SplxAI's scan found an average of 4 agents and 3
   tools, a maximum of 17 agents, and 20+ detected risks in several of the most complex
   projects. Complexity without guardrails increases attack surface rather than credibility.
3. **No guardrails or error paths.** The same scan found only a minority of projects implemented
   misuse safeguards or layered defenses. Zyrelyx's rubric explicitly scores failure handling,
   latency, rate limits and edge cases.
4. **Unverified or fabricated claims.** Zyrelyx's rules call out fabricated benchmarks and demo
   results as a disqualification offense. Winners show artifacts (repos, weights, traces,
   screenshots) that can be checked.
5. **Slides or a mockup instead of a running system.** The requirement is a working deployed
   build and a walkthrough of real execution.
6. **A demo that shows UI rather than agent execution.** The 3-minute cap forces a choice; the
   winners spend it on the workflow and its output, not on a product tour.
7. **Breadth over depth.** Several half-features with no end-to-end path. The winners pick one
   scenario and finish it.
8. **A write-up with no architecture, setup or limitations.** If judges cannot see how to run it
   or how it fails, the technical-architecture score suffers.
9. **Ignoring the sponsor's primitives.** The track winners use the sponsor's actual agent
   runtime, memory or retrieval (AgentCore, Atlas Vector Search, AutoScientist, Gemini Live), not
   just its logo.
10. **Uncredited third-party code or pre-built products submitted as new work.** Explicit
    disqualification in the Zyrelyx rules.

## Sources

All accessed 2026-12-22.

**Zyrelyx (no past winners)**
- Zyrelyx Global AI Hackathon, Devpost overview: https://zyrelyx-global-ai-hackathon.devpost.com/
- Rules: https://zyrelyx-global-ai-hackathon.devpost.com/rules
- Dates: https://zyrelyx-global-ai-hackathon.devpost.com/details/dates

**Anthropic**
- Anthropic x USC Claude Hackathon gallery: https://anthropic-usc-hackathon.devpost.com/project-gallery
- Claude Cortex: https://devpost.com/software/claude-cortex
- Anthropic Hackathon (GT HackerHouse x CBC) gallery: https://anthropic-hackathon.devpost.com/project-gallery
- VRoom: https://devpost.com/software/vroom-cm18hl
- VRoom repository: https://github.com/deadly-nightshade/anthropic-hackathon-2025
- QED: https://devpost.com/software/qed-1pmerw

**Fetch.ai / Google / GitLab / MongoDB**
- TravelGenie: https://devpost.com/software/travelgenie-ai-agent
- AI in Action event page: https://ai-in-action.devpost.com/
- AI in Action gallery: https://ai-in-action.devpost.com/project-gallery
- Pipeline Doctor: https://devpost.com/software/pipeline-doctor
- Vani Chitkara, Pipeline Doctor win post (LinkedIn): https://www.linkedin.com/posts/vani-chitkara_hackathonwinner-gitlab-springboot-activity-7359078397471346688-yB_0
- Google Cloud Rapid Agent Hackathon gallery: https://rapid-agent.devpost.com/project-gallery
- Gemini 3 Hackathon gallery: https://gemini3.devpost.com/project-gallery
- Gemini Live Agent Challenge gallery: https://geminiliveagentchallenge.devpost.com/project-gallery
- Devpost blog, "How Iron Man Inspired a Win at the Gemini Live Agents Challenge": https://info.devpost.com/blog/how-iron-man-inspired-a-win-at-the-gemini-live-agents-challenge

**AWS**
- AWS AI Agent Global Hackathon: https://aws-agent-hackathon.devpost.com/
- Gallery: https://aws-agent-hackathon.devpost.com/project-gallery
- AegisAgent: https://devpost.com/software/aegisagent-an-insurance-claim-app-fully-developed-by-kiro
- Fraud alert triage: https://devpost.com/software/ai-driven-multi-agent-fraud-alert-triage-system
- Marie Carlton (AWS), re:Invent winner announcement (LinkedIn): https://www.linkedin.com/posts/marie-carlton_aws-ai-aiagents-activity-7402066414859378688-Vqvu

**Adaption Labs**
- AutoScientist Challenge announcement: https://adaptionlabs.ai/blog/autoscientist-challenge
- PolyChart portfolio: https://carsonrodrigues.com/adaption-autoscientist
- PolyChart write-up: https://carsonrodrigues.com/blog/adaption-autoscientist-first-place
- Hackyard x Adaption case study (SecondKey): https://hackyard.org/business/adaption
- Nishtha Saxena, Model Autopsy X win post (LinkedIn): https://www.linkedin.com/posts/nishtha-saxena-aa1461411_engineering-failure-before-it-happens-winning-activity-7527103236579807232-mG69
- Jainam Shah, HelaLM 1st place Language category (LinkedIn): https://www.linkedin.com/posts/jainamshahh_super-happy-to-finally-share-helalm-activity-7483602530753486848-Rw0W

**Agent security / judging context**
- SplxAI, "OpenAI Used Agentic Radar to Judge Europe's Largest AI Hackathon": https://splx.ai/blog/openai-aitinkerers-hackathon-agentic-radar-insights

**Deep Agents / OpenAI**
- Deep Agents Hackathon: https://deep-agents-hackathon.devpost.com/
- Gallery: https://deep-agents-hackathon.devpost.com/project-gallery
- pFMEA Agent: https://devpost.com/software/pfmea-agent
- DataGrid: https://devpost.com/software/datagrid
- OpenAI Build Week gallery: https://openai.devpost.com/project-gallery
- Second Voice: https://devpost.com/software/second-voice-uk1peq
- OpenAI Open Model Hackathon gallery: https://openai2025.devpost.com/project-gallery
