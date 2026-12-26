# Real rivals and what wins: Zyrelyx field notes

**Compiled:** 2026-12-26 for Crosscheck.
**Question:** Who are Crosscheck's *actual* competitors at the Zyrelyx Global AI
Hackathon, and why do simple or rough-looking projects sometimes beat more polished
technical entries?

**Access limit.** Devpost is Cloudflare-blocked from this environment (direct fetch and
the `r.jina.ai` reader both return 403). The Zyrelyx project gallery could not be
browsed. The Zyrelyx entries below were visible through search-engine snippets; titles
and descriptions are truncated or paraphrased and marked accordingly. Do not treat this
as a complete or final field list. Everything else is from primary winner blogs or the
projects' own repositories.

## 1. Public Zyrelyx entries visible on 2026-12-26

The event had 1,463 participants on the Devpost page at this check. Only a small slice of
submitted projects was indexed by search.

| Project | Visible description | Link | Archetype |
| --- | --- | --- | --- |
| **RepoWatch** | Watches GitHub repos (releases, security advisories); LLM explains advisories with a deterministic template fallback so the demo never depends on one model call. | devpost.com/software/repowatch | Ops / dev tooling |
| **Mailtrail** | "Accountable agent desk for a shared inbox" - live mail via Agentboxd, fictional Northstar Coffee dataset, 17 eval cases. | devpost.com/software/mailtrail-d6s8p3 | Vertical agent + evals |
| **PolicyPulse** | Title only; video linked. | devpost.com/software/policypulse-grcpvl | Policy/GRC agent |
| **What If I'm Out?** | Title only; video linked. | devpost.com/software/what-if-i-m-out | Consumer/ops agent |
| **BidSathi** | Title only; video linked. | devpost.com/software/bidsathi | Vertical bidding agent |
| **SARATHI VOICE** | Multi-agent business-ops coordinator for small business owners. | devpost.com/software/sarathi-voice-s3oy6d | Orchestration / vertical |
| **Stand-in** | Title only. | devpost.com/software/stand-in-ai25sg | Unknown |
| **Zyrelyx - citation-verified compliance agent** | Takes a doc + machine-readable checklist; every finding carries a quote, and the quote is separately proved to exist in the doc. | devpost.com/software/zyrelyx-citation-verified-compliance-agent | **Verification archetype** |
| **MintLens** | Contract verification for BNB Smart Chain; receipt-grade verdicts SAFE/CAUTION/AVOID/NEEDS_REVIEW with on-chain evidence; live demo, no install. | devpost.com/software/mintlens-know-before-you-mint | **Verification archetype** |
| **AegisSwarm** | Self-healing multi-agent FinOps runtime; separates probabilistic planning from deterministic execution; token budgets. | devpost.com/software/aegisswarm-self-healing-multi-agent-finops-runtime | Orchestration / FinOps |
| **RelayForge** | Multi-agent ops console: Planner/Researcher/Executor/Critic relay a support ticket; human approves every handoff; budgets + guardrails. | devpost.com/software/relayforge-w96nyd | Orchestration / support |
| **AegisFlow** | Credential-focused multi-agent flow. | devpost.com/software/aegisflow-n0jtfe | Orchestration |
| **CreatorRevenue AI** | Creator revenue optimization with a loss gate (projected lift > 0) and abstention. | devpost.com/software/creatorrevenue-ai | Vertical + abstention |

Additional GitHub repos found by search that reference the event (not confirmed as
separate submissions): `pobblyboo/sentinel` and `pinpixel/sentinel-zyrelyx` (multi-agent
suspicious-link verifier, zero deps, no API key), `Eren-D-Yaeger/quota-mesh`
(multi-region LLM inference router), `Ipan8/aegis-guardian`,
`Afar88/qc-lab-copilot` (QC for food/dairy), `mukilan-rajasekar/filingdiff`
(SEC filings diff), `aya71404/veriflow-zyrelyx-2026` (fault-tolerant multi-agent DAG
runtime), `MuhammadNabiyev/rules-scout`.

**Read:** the field is crowded with multi-agent orchestration demos and vertical agents.
Verification is a smaller niche, but Crosscheck is not alone: MintLens and the
citation-verified compliance agent already sell "verifiable verdict" stories. Crosscheck
must show a *stronger, re-executable proof for a number* - not just claim to verify.

## 2. Why simple / rough / narrow projects win (2025-2026 evidence)

### OpenAI Build Week (Jul 2026, ~47,000 builders, 8,000+ projects)

- **Sentinel (2nd, Developer Tools)** audits MCP servers for security risks using
  deterministic static analysis plus a tightly constrained model review in source context.
  The builder's own summary: "Constraining a model is harder than prompting one... Most
  of my work wasn't prompt engineering. It was building schema checks, rules against
  citing code that doesn't exist..." No flashy UI; the product is a report.
  Source: <https://openai.com/blog/build-week-winners>.
- **Echo Canvas (1st, Developer Tools)** uses deterministic geometry/DSP and a model only
  as a constrained authoring/explanation layer.
- **Dấu (2nd, Apps for Your Life)** decides what AI should *not* do; deterministic signal
  processing evaluates, the model coaches.
- **Pulse (2nd, Work & Productivity)** uses deterministic, auditable code for the
  resuscitation workflow and asks the team to confirm unclear evidence.

### Gemini 3 Hackathon (Jan-Apr 2026, 4,499 projects)

- **Globot (Grand Prize)** is a multi-agent supply-chain disruption reviewer that uses
  **mock data by default**, says so plainly, and puts a human approval gate on every
  recommendation. It won 1st of 4,499 on operator journey, legible map and honest limits.
  Source: <https://github.com/Vector897/Globot>;
  <https://info.devpost.com/customer-stories/google-hackathons-on-devpost>.

### Build with DataHub Agent Hackathon (Jul-Aug 2026, 600+ projects)

Closest category analogue to Crosscheck's "verification" story:

- **Project Blackbox (Grand Prize)** answers "revenue just jumped - is this real?" by
  proving root cause through a **machine-enforced evidence gate**: "When the agent cites
  evidence that does not reference the asset it is investigating, the gate stops the
  run." It ships an eval harness including failures and an ablation.
  Source: <https://datahub.com/blog/meet-the-winners-of-build-with-datahub-the-agent-hackathon>.
- **Hindsight** - "An agent that reports its own success proves nothing." Every write is
  verified by reading back through a different API; verdict defaults to
  `insufficient_evidence`.
- **Culprit** - stack trace for model decay on 19.3M real taxi records; rejected its own
  first fix that would have destroyed 87,693 rows; every headline number checked by a
  script.

### The cautionary comparable: Attest Fleet (All Things Agentic, Aug-Oct 2026, ~12,000 participants)

Attest Fleet was a multi-agent support fleet with an **auditor that checks each agent's
"done" claim against the record**, 40 test tickets, and a published silent-failure rate.
It did **not** place among 16 winners. The author's post-mortem:

- video opened on a number, not a person;
- one event is not a result ("tens of thousands of rows checked" is what winners showed);
- unfinished blog/social posts ("a draft earns nothing");
- no live uncut task.

Source:
<https://carsonrodrigues.com/blog/attest-fleet-all-things-agentic>.

**Lesson:** "verification of agent claims" is not self-evidently compelling. It must be
shown as a product moment with a person, a concrete caught error, and a finished
submission.

## 3. What the Zyrelyx judges and theme reward

Listed judges include a McKinsey associate partner, an AI product manager/researcher and
an AI product leader. Theme: "architect, deploy, and scale next-generation AI agents and
autonomous SaaS."

- **McKinsey / product reader:** asks "so what, who pays?" A named buyer and a short
  economics sentence beat a protocol essay. Honest limits help; jargon hurts.
- **AI PM / researcher:** wants a falsifiable claim and measurement. A concrete caught
  error beats an abstract "verified" claim; a tamper demonstration beats a promise.
- **AI product leader:** wants end-to-end execution: one command to run, a live working
  UI, and a clear proof moment.

## 4. Blunt diagnosis of Crosscheck

- **Seen in 60 seconds today:** a console, a dispute ($115,722.63 -> $97,653.58), a
  ruling, a receipt. It reads as a research talk about a protocol, not a product a team
  buys.
- **Invisible:** protocol invariants, 900+ tests, mutation testing, DuckDB/Postgres
  pushdown, MCP/SDK, crash-resume. All real, but mostly invisible to a skim judge.
- **Feels like over-engineering:** test/mutation/adr detail in the first read. Keep it in
  the repo; do not lead with it.
- **Could be mistaken for a non-AI dev tool:** the offline policy runs the showcased
  demo; no model is on screen. Be explicit: the model is swappable; the protocol is the
  product.
- **Not different from rivals on answer surface:** never compete with Hex/Julius/Snowflake
  on "ask a question, get a chart." Compete as the verification layer those tools call.

## 5. What a winning version of Crosscheck looks like

**One sentence:**
"Crosscheck is the verification layer your analytics agent calls: a number is published
only when a second method re-derives it, and every answer ships a receipt anyone can
re-run - including the wrong attempt it caught."

**First 15 seconds of the story:**
"This number is going into a board deck. It is wrong by $18,069.05. Watch the protocol
catch it."

**The moment a judge can touch:** `/verify` loads a real receipt; the judge edits the
answer or a re-executed step and re-seals it; the verifier still rejects it because the
SQL and independent recompute no longer reproduce the evidence. This is Crosscheck's
answer to "why not just trust the model?" and it is the one moment a chat wrapper cannot
copy.

## 6. High-leverage changes buildable without user-only publication steps

1. **Lead with the person and the caught error** (hero, title, video opening, Devpost
   subtitle): the board-deck number wrong by $18,069.05, not "multi-agent protocol".
2. **Make `/verify` the wow moment**, linked from the hero, nav, runs table and console:
   stateless receipt re-execution plus a tamper lab that re-seals a forgery and rejects
   it on evidence.
3. **Rename the identity** to "the verification layer your analytics agent calls" while
   keeping "the model can be wrong, the protocol is what is right" as the proof line.
4. **Add a "who pays" sentence**: an analytics/finance team preparing a board-level or
   audited report; per-verified-answer pricing like the consumption meters the market
   already uses.
5. **Re-cut the 60-90s film around the concrete story and tamper lab**; cut the metrics
   breadth and test-count cards from the main cut (keep them in the walkthrough and judge
   pack). Label the offline policy honestly; if no model key exists, do not imply a model
   ran.
6. **External proof point** (if a public dataset can be added safely): one recognizable
   public dataset run showing the same caught hazard, or a named pilot/quote. Never
   fabricate either.

## What not to do

- Do not add more framework features or tests before the judge-facing story and tamper
  lab are live and checked.
- Do not claim "verified" without showing a concrete check; rival verification entries
  will be judged on whether a caught error is visible.
- Do not hide the offline policy, same-author limitation, temporary URL or missing public
  uploads. State them plainly; judges reward honesty.
- Do not attempt to beat enterprise analytics suites on breadth. Crosscheck's job is one
  verified number with a receipt.
