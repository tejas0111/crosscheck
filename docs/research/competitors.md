# Competitor & Adjacent-Product Analysis

**Scope:** agent orchestration, agent observability, agent evaluation, and AI developer tooling.
**Date of research:** 2026-12-22. **Method:** each vendor's official site/docs/pricing page was fetched
directly (links per product). Prices below are copied from official pages only. Anything I could not
confirm on an official page is marked **unverified** and is excluded from the table.
TTV (time-to-value) and "wow moment" are my assessments, not vendor claims.

---

## Summary table

| # | Product | Category | Target user | Core workflow | TTV (assessment) | "Wow" moment | Pricing model (verified) | Gap a judge would notice |
|---|---------|----------|-------------|---------------|------------------|--------------|--------------------------|--------------------------|
| 1 | **LangSmith** | Agent observability + eval | Agent teams already shipping, often LangChain/LangGraph | Instrument → trace → evaluate → promote to dataset → monitor | Minutes to first trace; hours to first eval | Trace waterfall with full tool-call tree and cost, then one click "turn this bad run into an eval" | Developer $0 (5k base traces/mo, 1 seat); Plus $39/seat/mo (10k traces); Enterprise custom; usage in LSUs, $1/LSU | Everything is LangChain-shaped; non-LangChain stacks get a second-class experience |
| 2 | **LangSmith Agent Server** (formerly LangGraph Platform / LangSmith Deployment) | Agent runtime / deployment | Teams that built on LangGraph and need stateful production APIs | Push graph → deploy → threads, cron, webhooks, assistants API, MCP exposure | Hours (needs a graph + container); 1-click only for templates | Local graph becomes a stateful, resumable HTTP service with a Studio UI | Included in Plus (1 small serverless server); metered compute in LSUs (runtime, memory, DB); Enterprise self-host/hybrid | Deep LangGraph lock-in; opaque metered billing; no "deploy any framework" path |
| 3 | **CrewAI** | Multi-agent orchestration (+ AMP platform) | Business teams and engineers who want role-based agent teams | Define roles/goals/tasks in YAML or Studio → run crew → flows for determinism | Minutes to first crew; hours for flows | Three role-playing agents (researcher, writer, critic) completing a task end-to-end, visually | Open-source framework free; AMP Basic free (50 workflow executions/mo); Enterprise custom | Free tier stops at 50 executions; the jump from "demo crew" to governed production is a sales call |
| 4 | **AG2 / AutoGen** | Multi-agent orchestration framework | Python researchers and agent engineers | ConversableAgent + GroupChat/Swarm → tools → human-in-the-loop | Minutes to first agent; hours to multi-agent patterns | GroupChat where agents debate, an LLM picks the next speaker, and the task converges | Apache-2.0 OSS, free; no official hosted pricing verified | Great protocol playground, thin product surface: no first-party eval/deploy/observability suite |
| 5 | **Temporal** | Durable execution / workflow orchestration | Platform engineers running long-running, business-critical workflows | Write workflows as code → workers → activities → retries/timers/signals | Hours locally; days to production-hardened | Kill a worker mid-workflow and the workflow resumes exactly where it was, with full history | OSS free (self-host); Cloud PAYG $0 + $150 credits, $5/mo credits after 90 days; Business from $500/mo; Enterprise/Mission Critical custom; Actions $50/M (first 5M) | Extremely powerful but LLM-unaware: no token budgets, agent tracing, or eval concepts |
| 6 | **Inngest** | Event-driven durable functions (+ agent evals) | Product engineers and AI teams on serverless/TS/Python | Wrap code in `step.run()` → events trigger functions → retries, flow control, observability | Minutes locally (`npx inngest-cli dev`); hours to deploy | Local dev server instantly shows each step's trace, and only the failed step retries | Free $0 (50k executions, 5 concurrent steps, 5 seats); Pro from $99/mo (1M executions, 15 seats); Business from $499/mo (10M); Enterprise custom; OSS self-hostable | Agent story is a bolt-on to a workflow engine; eval product is young |
| 7 | **Arize Phoenix** (+ Arize AX) | Open-source AI observability + eval | AI engineers who want OTel-native tracing, local-first | Instrument with OpenTelemetry → trace → evaluate → experiment → iterate prompts | Minutes locally (`pip install` + `phoenix serve`); hours for evals | A fully local, open-source trace UI with evals in a notebook, no signup and no paywalled tier | Phoenix OSS: free to self-host, no paywalled tier. AX: Free (25k spans/mo, 1 GB, 15-day retention); Pro $50/mo (50k spans, 10 GB, 30 days); Enterprise custom | OSS Phoenix is dev-local; production-grade managed path is Arize AX and the migration is not seamless |
| 8 | **Braintrust** | Eval + observability | AI product teams that are eval-first | Log traces → define scorers → run experiments → compare → gate releases | Minutes with SDK; hours to a meaningful experiment suite | Side-by-side experiment diff in the playground: see score deltas before shipping | Starter $0 (1 GB processed data, 10k scores, 14-day retention, unlimited users); Pro $249/mo (5 GB, 50k scores, 30-day); Enterprise custom | $249 entry price for real retention; eval infrastructure assumes you already know what "good" means |
| 9 | **W&B Weave** (now under CoreWeave Forge) | LLM observability + eval | ML teams already using Weights & Biases | `weave.init()` → trace → score → compare runs in the same W&B project | Minutes if already on W&B; hours otherwise | One line of code and your agent traces sit next to your model-training runs in the same dashboard | Free $0 (1 GB/mo Weave ingestion); Pro from $60/mo (1.5 GB, then $0.10/MB); Enterprise custom; free academic Pro | Trapped in the W&B/CoreWeave gravity well; weak standalone story for agent-only teams |
| 10 | **Humanloop** | Prompt management + eval + observability | Enterprise product teams with PM/domain-expert collaborators | Manage prompt versions → evaluate → deploy tags → monitor logs | Hours to days; enterprise features behind sales | A PM edits a prompt, runs an eval, and ships a tagged deployment with no engineer in the loop | Free trial tier (2 members, 50 eval runs, 10k logs/mo); Enterprise custom (quote); startup program | Enterprise sales gate; no public price; company is joining Anthropic (per its own banner) |
| 11 | **Mastra** | TypeScript agent framework + platform | TypeScript/Node developers (Next.js, React) | Agent + workflow + memory + evals in TS → deploy to own infra or Mastra Platform | Minutes for a TS dev; hours to deploy | `npm create mastra` gives a typed agent with a local playground, evals and tracing without leaving TypeScript | OSS Apache-2.0 core; Platform Free $0, Starter $25/mo, Team $250/mo, Enterprise custom; compute/egress/observability overages | Younger ecosystem than Python; platform pricing adds up once you need dedicated projects |
| 12 | **OpenAI Agents SDK** | Agent orchestration framework | Developers building agents on OpenAI models | Agents + handoffs + guardrails + sessions + tracing → run loop | Minutes to hello world; hours to multi-agent | A triage agent handing off to specialists with guardrails, in ~50 lines of plain Python | MIT OSS, free; you pay the model provider for inference (no separate SDK fee) | Model-provider gravity; no built-in eval/ops product beyond tracing; primitives, not a workflow platform |

> Note: **LangGraph Platform** is now marketed as **LangSmith Agent Server** (LangSmith Deployment).
> langchain.com/pricing as of 2026-12-22 lists "LangSmith Agent Server" with the LangGraph APIs; older
> blog posts still say "LangGraph Platform". Treat the name as in transition.

---

## Per-product notes

### 1. LangSmith
- **Target user:** agent teams already shipping code, especially (but not only) LangChain/LangGraph users.
- **Core workflow:** instrument → trace → inspect → evaluate → turn failures into datasets → monitor online.
- **TTV:** minutes to a first trace; an afternoon to a first offline eval.
- **Wow moment:** the trace waterfall shows every LLM call, tool call, token count and cost, and a bad run can be converted into a regression case from the UI.
- **Pricing (verified):** Developer $0/seat (up to 5k base traces/mo, 1 seat); Plus $39/seat/mo (10k base traces, unlimited seats, Agent Server access); Enterprise custom. Usage is metered in LSUs, **$1.00/LSU**. Base traces retain 14 days, extended 180 days.
- **Gap:** the product's center of gravity is the LangChain ecosystem. A team on CrewAI, AG2, Mastra or a custom loop can send traces, but the eval/deploy ergonomics are tuned for LangChain. Also, the feature surface (Engine, Sandboxes, Fleet, Gateway) is now so broad that the "which product am I buying?" story is hard for a newcomer.
- **Sources:** https://www.langchain.com/pricing · https://docs.langchain.com/langsmith/

### 2. LangSmith Agent Server (formerly LangGraph Platform)
- **Target user:** teams that have a LangGraph graph and need it running as a stateful production service.
- **Core workflow:** build graph locally → deploy → use threads, assistants, cron, webhooks and MCP exposure via the API.
- **TTV:** hours at best (you need a working graph and a deployable container); fast only from a template.
- **Wow moment:** the local graph becomes a resumable HTTP service with thread state, streaming intermediate steps, and a Studio UI to poke at it.
- **Pricing (verified):** Plus includes 1 small serverless Agent Server; additional compute is metered in LSUs (runtime compute 0.0675 LSU/vCPU-hr, memory 0.0090 LSU/GiB-hr, DB compute 0.177 LSU/vCPU-hr, DB memory 0.025 LSU/GiB-hr). Enterprise gets self-hosted/hybrid deployment.
- **Gap:** total lock-in to LangGraph. If the hackathon team is not on LangGraph, this product is irrelevant; no "deploy any agent" path exists. Metered LSU billing is also hard to reason about before you deploy.
- **Sources:** https://www.langchain.com/pricing · https://github.com/langchain-ai/langgraph (MIT)

### 3. CrewAI
- **Target user:** business teams and engineers who want role-based agent teams with minimal code.
- **Core workflow:** define roles/goals/tasks (YAML or Studio) → run a crew → add Flows when determinism is needed → deploy on AMP.
- **TTV:** minutes to a first crew; hours to a Flow.
- **Wow moment:** three role-playing agents (researcher → writer → critic) complete a task end-to-end, visibly, from a short config.
- **Pricing (verified):** open-source framework free; AMP Basic free with **50 workflow executions/month**; Enterprise custom (SSO, RBAC, VPC, governance). Third-party articles quoting a $25/mo "Professional" plan or a $99 AWS Marketplace plan are **not on the official pricing page as of 2026-12-22 → unverified/possibly stale**.
- **Gap:** the free-to-paid cliff is steep: 50 executions is a demo, not a product. Observability, governance and deployment are all Enterprise. A judge will notice that the OSS framework and the commercial platform are almost different products.
- **Sources:** https://crewai.com/pricing · https://crewai.com

### 4. AG2 / AutoGen
- **Target user:** Python researchers and engineers exploring multi-agent patterns.
- **Core workflow:** `ConversableAgent` → tools → `GroupChat`/`Swarm` → human-in-the-loop → run.
- **TTV:** minutes to a first agent; an hour to a group chat.
- **Wow moment:** a GroupChat where the LLM picks the next speaker and the agents debate until the task converges.
- **Pricing (verified):** Apache-2.0 open source, free. **No official hosted pricing page verified**; do not assume a paid cloud exists.
- **Gap:** it is a protocol/toolkit, not an ops product: no first-party eval, tracing, deployment or cost dashboard. Great for a hackathon demo of "agents talking", weaker as a production story. The AutoGen→AG2 fork history also confuses newcomers.
- **Sources:** https://docs.ag2.ai/latest/docs/home/quickstart · https://github.com/ag2ai/ag2 (Apache-2.0)

### 5. Temporal
- **Target user:** platform engineers owning long-running, business-critical workflows.
- **Core workflow:** workflows as code → workers → activities → retries, timers, signals, queries; durable history is the product.
- **TTV:** hours locally; days to a production-hardened deployment.
- **Wow moment:** kill a worker mid-workflow and the workflow resumes exactly where it left off, with an inspectable event history.
- **Pricing (verified):** OSS free/self-hosted; Temporal Cloud pay-as-you-go from $0/mo with $150 free credits (90 days) and $5/mo usage + $5 support credits afterwards; Business from $500/mo (2.5M Actions included); Enterprise and Mission Critical custom. Actions $50 per million for the first 5M, storage $0.042/GBh active and $0.00105/GBh retained, support 10% of usage.
- **Gap:** LLM-unaware. No token budgets, no agent tracing, no eval concepts, no prompt/version management. An agent team ends up gluing Temporal to 3 other tools. This is exactly where an "agent-native durable runtime" could win.
- **Sources:** https://temporal.io/pricing

### 6. Inngest
- **Target user:** product engineers and AI teams on TypeScript/Python serverless stacks.
- **Core workflow:** wrap code in `step.run()` → events trigger functions → automatic retries, concurrency, throttling, observability; AgentKit and Agent Evals for AI workflows.
- **TTV:** minutes locally with `npx inngest-cli dev`; hours to deploy.
- **Wow moment:** the local dev server instantly renders each step of a run, and a failed step retries without re-running the successful ones.
- **Pricing (verified):** Free $0 (50k executions, 5 concurrent steps, 5 seats, 24h trace history); Pro from $99/mo (1M executions, 100 concurrent steps, 15 seats, 7-day traces); Business from $499/mo (10M executions); Enterprise custom. Self-hosting is possible (open source).
- **Gap:** agent functionality is a layer on a workflow engine. Evals, prompt management and agent-specific debugging are thinner than in dedicated observability tools. The mental model (`step.run`) is excellent for durable code but not a full agent platform.
- **Sources:** https://www.inngest.com/pricing

### 7. Arize Phoenix (+ Arize AX)
- **Target user:** AI engineers who want OpenTelemetry-native, local-first tracing and evals.
- **Core workflow:** instrument with OTel → `phoenix serve` → trace → evaluate → experiment → prompt iteration.
- **TTV:** minutes locally; hours to a real eval set.
- **Wow moment:** a fully local, open-source trace UI with evaluation runs in a notebook, no signup, no paywalled tier.
- **Pricing (verified):** Phoenix OSS is free to self-host with **no paywalled tier** (per Arize). Arize AX: Free (25k spans/mo, 1 GB ingestion, 15-day retention, unlimited users/evals); Pro **$50/mo** (50k spans, 10 GB, 30 days); Enterprise custom (SaaS or self-hosted).
- **Gap:** the OSS product is dev-local; the managed production path is a different product (AX) with span/GB limits. Migration, alerting and team workflows between the two are the weak seam. Also, evals are powerful but require you to write them.
- **Sources:** https://arize.com/pricing/ · https://arize.com/docs/phoenix

### 8. Braintrust
- **Target user:** AI product teams that are eval-first and want a shared source of truth.
- **Core workflow:** log traces → write scorers (code, autoevals, LLM-judge) → run experiments → compare → gate releases.
- **TTV:** minutes with the SDK; hours to a meaningful suite.
- **Wow moment:** the side-by-side experiment diff in the playground shows score deltas per test case before you ship a prompt change.
- **Pricing (verified):** Starter $0 (1 GB processed data, 10k scores, 14-day retention, unlimited users); Pro **$249/mo** (5 GB, 50k scores, 30-day retention, RBAC); Enterprise custom. Overage: $4/GB Starter and $3/GB Pro for processed data; $2.50/1k and $1.50/1k scores. Braintrust credits $1 each.
- **Gap:** the entry paid tier is expensive for a hackathon team, and retention is short on free. The tool assumes you already know what "good" looks like; it does not help you discover failure modes from raw traffic as strongly as newer "pattern discovery" features claim to.
- **Sources:** https://braintrust.dev/pricing · https://braintrust.dev/docs/plans-and-limits

### 9. W&B Weave (CoreWeave Forge)
- **Target user:** ML teams already standardized on Weights & Biases.
- **Core workflow:** `weave.init()` → trace LLM calls → score → compare evaluation runs alongside model-training runs.
- **TTV:** minutes if already on W&B; hours otherwise.
- **Wow moment:** one line of code and agent traces land next to training runs in the same W&B project.
- **Pricing (verified):** Free $0 (1 GB/mo Weave data ingestion); Pro from **$60/mo** (1.5 GB/mo ingestion, then $0.10/MB; 30-day trial); Enterprise custom; free Pro for academic research. As of Dec 2026 the W&B pricing page serves **CoreWeave Forge** pricing (W&B is now part of CoreWeave).
- **Gap:** the agent product is a satellite of the W&B experiment-tracking universe. For an agent-only team, it feels heavy and the standalone value is unclear; the CoreWeave rebrand also adds confusion about the product's future.
- **Sources:** https://wandb.ai/site/pricing · https://wandb.ai/site/weave/

### 10. Humanloop
- **Target user:** enterprise product teams mixing engineers with PMs/domain experts.
- **Core workflow:** prompt management + versioning → offline/online evals → tagged deployments → log monitoring → human review.
- **TTV:** hours to days; the enterprise features are behind sales.
- **Wow moment:** a non-engineer edits a prompt in the UI, runs an eval, and ships a tagged deployment without touching code.
- **Pricing (verified):** free trial tier with 2 members, 50 eval runs, 10k logs/month; Enterprise custom quote (SSO/SAML, RBAC, VPC, HIPAA, SLAs); startup program. A banner on the official pricing page reads **"Humanloop is joining Anthropic."**
- **Gap:** no public self-serve price and no clear post-acquisition roadmap. A judge would notice that the "PM-friendly eval workspace" is a real need but this product is enterprise-only and in transition.
- **Sources:** https://humanloop.com/pricing · https://humanloop.com/docs/

### 11. Mastra
- **Target user:** TypeScript/Node developers building in Next.js, React or a Node server.
- **Core workflow:** `npm create mastra` → agents + workflows + memory + evals + tracing in TS → deploy anywhere or to Mastra Platform.
- **TTV:** minutes for a TS developer; hours to a deployed app.
- **Wow moment:** a typed agent with memory, tools, a workflow engine and a local playground appears from one scaffold command, entirely in TypeScript.
- **Pricing (verified):** OSS core Apache-2.0, free. Platform: Free $0, Starter **$25/mo**, Team **$250/mo**, Enterprise custom; compute, egress and observability events metered (e.g. $0.25/vCPU-hour, $10 per 100k events).
- **Gap:** the ecosystem is much younger than Python's, and the platform tiers get expensive once you need a dedicated project. Cross-language teams end up with two stacks.
- **Sources:** https://mastra.ai/pricing · https://mastra.ai

### 12. OpenAI Agents SDK
- **Target user:** developers building agents on OpenAI models (Responses API).
- **Core workflow:** define `Agent` → tools → handoffs/agents-as-tools → guardrails → sessions → run loop → tracing.
- **TTV:** minutes to hello world; an hour to a multi-agent handoff.
- **Wow moment:** a triage agent handing off to specialists with input/output guardrails, in ~50 lines of plain Python, with tracing already on.
- **Pricing (verified):** MIT-licensed open source; there is no separate SDK subscription. You pay the model provider for inference used by your agents.
- **Gap:** provider gravity and no ops surface beyond tracing to the OpenAI dashboard. It gives primitives, not an eval, deployment or cost-governance product. Teams outgrow it quickly and glue it to LangSmith/Braintrust/etc.
- **Sources:** https://openai.github.io/openai-agents-python/ · https://github.com/openai/openai-agents-python (MIT)

---

## Also checked (outside the main table)

- **Vellum** – its status is ambiguous. As of Dec 2026, `vellum.ai` presents a "personal intelligence" assistant with Mighty/Super/Ultra plans ($30/$100/$200 per search snippets), while older material describes the LLM dev platform with a free Base plan. `docs.vellum.ai/pricing` returned 404 during research. **Pricing and product identity unverified**; do not quote in the pitch without a fresh check.
- **Adaption Labs** – exists (adaptionlabs.ai). Positions as an "intelligence platform that adapts at every layer": Adaptive Data, AutoScientist (automated custom model training), and adaptive interfaces. It is **adjacent but not an agent-orchestration/observability competitor**; a judge would see it as a model-training/data-quality play, not an agent ops product. Pricing not published on the pages I fetched → **unverified**.

---

## Gap map: 6 concrete underserved gaps

These are gaps that the 12 products above either leave open or serve only at enterprise scale.
Each gap includes the evidence and a hackathon-sized MVP that could fill it.

### G1. Framework-agnostic trajectory regression testing in CI
- **Evidence:** eval tools (Braintrust, LangSmith, Arize, Weave) mostly score final outputs or individual spans. Trajectory-level diffs (tool-call sequence changes, retry loops, handoff order) are not a first-class, cross-framework CI artifact. LangGraph's checkpointing is graph-native; Mastra's evals are TS-native.
- **Underserved because:** each vendor optimizes for its own SDK. Multi-agent systems regress in *trajectory*, not just output.
- **MVP:** a GitHub Action that ingests OTel spans, builds a canonical trajectory fingerprint, diffs it against a golden run, flags flaky tool call sequences, and posts a PR comment with cost/latency deltas.

### G2. Self-hostable production-failure → dataset → eval loop
- **Evidence:** LangSmith Engine clusters traces into issues and proposes eval coverage, but is Plus/Enterprise metered in LSUs (~7–45 LSUs per run, $1/LSU). Braintrust Patterns is credit-metered. Phoenix is OSS but its auto-clustering is thinner.
- **Underserved because:** automatic failure discovery is exactly what small teams need, yet it is priced for enterprises.
- **MVP:** an OSS clusterer that embeds failed traces, groups them, de-duplicates, labels likely root cause, and emits a ready-to-run eval dataset with one command.

### G3. Deterministic record/replay and fork of any agent run
- **Evidence:** LangGraph can time-travel within its own graph; LangSmith Sandboxes can snapshot/fork sandboxes; nothing offers provider-agnostic tool-call cassettes. Every framework re-runs and re-spends to reproduce a bug.
- **Underserved because:** replay requires intercepting both model and tool I/O across vendors, which framework vendors have no incentive to standardize.
- **MVP:** a proxy that records LLM/tool requests, replays them deterministically, and lets you branch from step N with a modified prompt or tool result ("what if the search returned this?").

### G4. Per-run budget and policy enforcement in the orchestration layer
- **Evidence:** Temporal and Inngest are durable but LLM-unaware. Observability tools report cost after the fact. LangSmith's LLM Gateway adds cost controls, but only inside LangChain's stack.
- **Underserved because:** cost control is split between infra (Temporal/Inngest) and observability (LangSmith/Arize/Braintrust), so nobody owns "this run may spend $2 and 90 seconds".
- **MVP:** a runtime wrapper with per-run token/time budgets and explicit policies: degrade model, summarize context, ask a human, or kill with an audit trail. Emit budget events as OTel spans.

### G5. Topology-aware debugging for multi-agent systems
- **Evidence:** trace UIs are span trees/timelines. CrewAI crews, AG2 GroupChat/Swarm, and OpenAI handoffs are *graphs of conversations*; who talked to whom, how many loops, and where a deadlock happened is hard to see.
- **Underserved because:** observability vendors inherited single-model tracing UIs and bolted on "agent" views.
- **MVP:** a graph replay view with message edges, per-agent cost and loop counters, deadlock/cycle detection, and a "why did agent B get this message?" inspector.

### G6. Self-serve eval/review workspace for domain experts
- **Evidence:** Humanloop (PM-friendly prompt/eval/review) is enterprise-quoted and joining Anthropic. CrewAI's Studio is free but shallow. Annotation queues in LangSmith/Arize exist but require engineering setup.
- **Underserved because:** the buyer with the domain rubric is not the engineer who instruments the SDK.
- **MVP:** share a trace link → a non-developer scores it against an inline rubric → scores land as eval cases → guardrailed prompt edits with a diff and re-run. No SDK, no seat-based enterprise contract.

### Also under-served (shorter list)
- **Judge calibration:** most tools let you write an LLM judge but not measure whether the judge agrees with humans over time (Arize/Braintrust have partial features; not a default).
- **Air-gapped, local-first full loop:** Phoenix is local-first for tracing/evals, but deployment + eval + dataset management in one offline binary is still rare.
- **Agent SLOs and alerting:** "p95 latency and success rate per agent, per tool" is still custom dashboards, not a product primitive.
- **Cost attribution per customer/tenant:** token spend is trace-level, rarely per end-user or per feature flag.

---

## Sources (all official unless noted)

- LangChain / LangSmith: https://www.langchain.com/pricing · https://docs.langchain.com/langsmith/
- LangGraph: https://github.com/langchain-ai/langgraph (MIT, verified via GitHub API)
- CrewAI: https://crewai.com/pricing · https://crewai.com
- AG2 / AutoGen: https://docs.ag2.ai/latest/docs/home/quickstart · https://github.com/ag2ai/ag2 (Apache-2.0)
- Temporal: https://temporal.io/pricing
- Inngest: https://www.inngest.com/pricing
- Arize Phoenix / AX: https://arize.com/pricing/ · https://arize.com/docs/phoenix
- Braintrust: https://braintrust.dev/pricing · https://braintrust.dev/docs/plans-and-limits
- Weights & Biases Weave: https://wandb.ai/site/pricing · https://wandb.ai/site/weave/
- Humanloop: https://humanloop.com/pricing · https://humanloop.com/docs/
- Mastra: https://mastra.ai/pricing · https://mastra.ai
- OpenAI Agents SDK: https://openai.github.io/openai-agents-python/ · https://github.com/openai/openai-agents-python (MIT)
- Adaption Labs: https://adaptionlabs.ai
- Vellum: https://vellum.ai/pricing (identity/pricing unverified as of 2026-12-22)
