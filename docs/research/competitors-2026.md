# Competitive landscape 2026: AI analytics agents, data verification and LLM output verification

**Prepared for:** Crosscheck (`zyrelyx-hackathon`)
**Date of research:** 2026-12-23
**Scope:** AI analytics agents, data quality/observability, LLM evaluation and verification, and the agent frameworks that touch them. The repo's earlier [`competitors.md`](competitors.md) covers agent orchestration and agent-observability products in depth; this document deliberately focuses on the three categories above and only summarises frameworks.

**Method.** Each vendor's official site, docs or pricing page was searched/fetched. Prices are list prices in USD read on 2026-12-23 unless a different date is given. Where a vendor publishes no price, I say so - "no public price" is not "free". Where a figure comes from a secondary source that quotes a vendor order form or pricing page, I mark it **(secondary)** and link the secondary source. Product claims are attributed to the page that makes them; I do not repeat a vendor's accuracy claim as fact.

> **Reading the date.** Several 2026 products were renamed, acquired or retired this year. I note the current name where a source establishes it, and flag consolidations in §5 because they change what a buyer can actually purchase.

---

## 0. The yardstick: what Crosscheck claims, in three testable parts

Crosscheck's proposition is not "we answer data questions with AI". It is:

1. **Independent method.** A number is shown only after a second agent re-derives it by a *different* method (SQL vs row-level Python), and the protocol rejects a verifier that repeats the analyst's method.
2. **Adjudication.** When the two disagree, a third agent rules on the artifacts, names the culprit and writes a targeted critique; the run then retries or escalates.
3. **Re-runnable receipt.** The accepted answer is sealed with both methods, both artifact hashes, the dataset hash and an event digest, and `crosscheck verify` re-executes each method - including the rejected attempt - and fails if the data or method changed.

For each product below I ask those three questions. That is the only fair way to compare a verification protocol with a notebook, a data-quality monitor or an eval platform.

**Legend for the comparison matrix**

- **No** - the capability is absent as a product concept.
- **Partial** - something adjacent exists (a semantic layer, a second computation, a stored trace) but it does not meet the claim.
- **Yes** - the product enforces it.

| # | Product | Category | Independent second derivation? | Disagreement adjudicated? | Portable re-runnable receipt? |
|---|---------|----------|-------------------------------|---------------------------|-------------------------------|
| 1 | Hex | AI analytics workspace | No | No | No |
| 2 | Julius | AI analysis workspace | No | No | No |
| 3 | Numbers (Apple) | Spreadsheet + AI assistant | No | No | No |
| 4 | Databricks Genie | Conversational analytics | No | No | No |
| 5 | Snowflake Cortex Analyst / Cortex Agents | Conversational analytics | Partial - semantic model + verified queries, one execution | No | No |
| 6 | ThoughtSpot Spotter | Conversational BI | Partial - semantic layer, one execution | No | No |
| 7 | BigQuery Conversational Analytics / Data Canvas | Conversational analytics | Partial - verified queries / glossary, one execution | No | No |
| 8 | Monte Carlo | Data + AI observability | No | No | No |
| 9 | Great Expectations | Data validation | No | No | No |
| 10 | Soda | Data quality / contracts | No | No | No |
| 11 | dbt tests | Data testing | Partial - unit tests compare expected vs actual on mock rows | No | No |
| 12 | Datafold | Data diff / CI testing | Partial - compares two dataset versions, not two methods for one answer | No | No |
| 13 | Braintrust | LLM eval + observability | No | No | No |
| 14 | LangSmith | LLM eval + observability | No | No | No |
| 15 | Guardrails AI | Output validation | Partial - single-pass validators (e.g. SQL syntax) | No | No |
| 16 | Galileo (Splunk Agent Observability) | Agent eval + guardrails | No | No | No |
| 17 | Arize Phoenix | AI observability + eval | No | No | No |
| 18 | Patronus Lynx | Hallucination judge | No | No | No |
| 19 | Cleanlab TLM | Trust scoring | Partial - multiple sampled LLM calls, not different methods | No | No |
| - | **Crosscheck** | **Verification protocol** | **Yes - enforced by the protocol** | **Yes - artifact-grounded ruling** | **Yes - re-executes both methods** |

The rest of this document justifies each row.

---

## 1. AI analytics agents

The category's shared shape in 2026: natural-language question -> generated SQL or Python -> executed against a warehouse or uploaded file -> table, chart and prose explanation, with the query visible on request. Trust is produced by **governed context** (semantic models, verified queries, glossaries) and by the human reading the generated code. None of these products gates the number on an independent re-derivation.

### 1. Hex
- **What it does.** An AI analytics platform combining agentic notebooks, conversational self-serve analytics and publishable data apps. The "Hex agent" writes and runs SQL/Python in notebook cells; the product markets "trusted data exploration" and has an MCP server so assistants can reach a Hex workspace. ([hex.tech/pricing](https://hex.tech/pricing/))
- **Who it is for.** Data teams and analysts; Team/Enterprise adds Explorer seats for business users.
- **Pricing.** Community free; Professional **$36/editor/month**; Team **$75/editor/month**; Enterprise custom. AI is metered in per-seat credits (5/30/40 on Community/Professional/Team, top-ups available) and larger compute is billed per minute ($0.32-$4.06/hour). ([hex.tech/pricing](https://hex.tech/pricing/))
- **Versus Crosscheck.** Same answer surface (ask, see SQL, get a result), different trust mechanism. Hex lets a human inspect the code and the notebook state; nothing forces a second derivation, nothing adjudicates a disagreement, and the notebook is not a portable receipt. Crosscheck's differentiator would be invisible in a Hex screenshot - which is exactly the positioning problem discussed in §6.2.

### 2. Julius
- **What it does.** An AI analysis workspace: upload a dataset, ask in plain English, and it writes and runs Python or R in a sandbox to return charts, tables and explanations; paid plans add Snowflake, BigQuery and Postgres connectors. By late 2026 it had broadened from data analysis into presentations, reports, websites, images and video. ([julius.ai/pricing](https://julius.ai/pricing); feature detail from [aitrendtool's review](https://aitrendtool.com/tools/julius-ai) (secondary))
- **Who it is for.** Individuals, analysts and small teams; Business supports up to 50 members.
- **Pricing.** Free with daily credits; Plus **$20/month** ($16 annual); Pro **$45/month** ($37 annual); Business **$450/month** ($375 annual); Enterprise custom. Credit-based, with no rollover. ([julius.ai/pricing](https://julius.ai/pricing); corroborated by [SaaSPic](https://saaspic.com/tools/julius-ai/) and [AI Stack Guides](https://aistackguides.com/blog/julius-ai-pricing-2026) (secondary))
- **Versus Crosscheck.** Julius optimises breadth and fluency - one workspace for many file types - and its correctness story is "the model wrote code you can read". There is no second method, no adjudication and no receipt. Crosscheck is narrower and could be sold *to* Julius-style users as the step that checks the number before they paste it into a deck.

### 3. Numbers (Apple Numbers + Intelligent Assistant)
- **What it does.** Apple's spreadsheet app. Numbers 16.0 adds a beta "Intelligent Assistant" that builds tables, writes formulas, suggests charts and explains features in chat; macOS 27 adds MCP support so external agents can read and edit a Numbers document. ([xlinexcel's hands-on summary](https://xlinexcel.com/numbers-intelligent-assistant) (secondary))
- **Who it is for.** Mac/iPad/iPhone consumers and small businesses - not warehouse teams.
- **Pricing.** The Numbers app is free; the AI assistant requires an Apple Creator Studio subscription, **$12.99/month or $129/year** in the US, per the same secondary source. ([xlinexcel](https://xlinexcel.com/numbers-intelligent-assistant) (secondary))
- **Versus Crosscheck.** Formula-level assistance inside a spreadsheet, with no verification protocol at all. It is included here because "Numbers" is on the brief: note the name collision with **Numbers Station**, an enterprise data-agent vendor ([numbersstation.ai](https://www.numbersstation.ai/)), and that `numbers.ai` resolves to a parked domain (403 when fetched). If the brief meant a different startup called Numbers, there is no verifiable 2026 product page for it; Apple Numbers is the documented product under that name.
- **Why it matters anyway.** It shows the "AI inside the spreadsheet" default: the assistant helps you *produce* a formula, not *check* the resulting number. That is the gap Crosscheck addresses.

### 4. Databricks Genie
- **What it does.** Conversational analytics over governed Databricks data: **Genie One** (chat/search and an AI coworker for business users), **Genie Agents** (curated no-code agents), **Genie Code** (coding assistant) and Genie Ontology. Databricks markets "trusted, governed answers". ([databricks.com/product/pricing/genie](https://www.databricks.com/product/pricing/genie))
- **Who it is for.** Databricks customers: business users asking questions, data teams curating agent spaces.
- **Pricing.** Pay-as-you-go in DBUs: **$0.07/DBU** after **150 free DBUs per named user per month** (~$10.50 in US East), plus SQL-warehouse compute. Genie One and Genie Agents LLM usage is free for named users through **2027-01-31**; service principals get no free allowance. ([Databricks Genie pricing](https://www.databricks.com/product/pricing/genie); [consumption guide](https://docs.databricks.com/aws/en/genie/consumption-guide))
- **Versus Crosscheck.** Genie's trust comes from Unity Catalog governance and curated context, not from re-deriving the answer. A wrong-but-plausible SQL result is still shown. Crosscheck is warehouse-agnostic and verifies the *claim*; Genie is the warehouse-native layer Crosscheck would need to integrate with to be usable (§6.3).

### 5. Snowflake Cortex Analyst / Cortex Agents / Snowflake Intelligence (CoWork)
- **What it does.** Cortex Analyst is Snowflake's managed text-to-SQL service over structured data, answering from a semantic model; Cortex Agents orchestrate Analyst with other tools; Snowflake Intelligence (reported renamed **Snowflake CoWork** in June 2026) is the chat surface. Snowflake now recommends calling Analyst through Cortex Agents. ([docs.snowflake.com Cortex pricing](https://docs.snowflake.com/en/user-guide/snowflake-cortex/pricing); [Cortex Analyst docs](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst); rename per [getdot.ai](https://www.getdot.ai/blog/snowflake-intelligence) (secondary))
- **Who it is for.** Snowflake customers: business users and analysts.
- **Pricing.** Standalone Analyst API: **67 platform credits per 1,000 successful messages** - roughly **$0.13-$0.27/question** at on-demand credit prices, before warehouse compute. Through Cortex Agents/CoWork it is token-based AI Credits at **$2.00** (global routing) or **$2.20** (regional) per credit, plus warehouse compute. ([Snowflake AI pricing](https://docs.snowflake.com/en/user-guide/snowflake-cortex/pricing); per-question arithmetic from [AgentSQL](https://agentsql.com/blog/snowflake-cortex-analyst-pricing) (secondary))
- **Versus Crosscheck.** The semantic model is the correctness mechanism: if the metric definition is right, the SQL is right. That is a *specification* strategy, not a *reproduction* strategy - a semantic model can be wrong, and nothing in the loop catches it. Crosscheck's second method is exactly the check a semantic layer lacks. Note also that Cortex Analyst's evaluation tooling is built around verified queries and eval runs, the same "curated ground truth" idea as LangSmith datasets.

### 6. ThoughtSpot Spotter
- **What it does.** ThoughtSpot's conversational analytics agent, live-querying Snowflake, Databricks, BigQuery and Redshift through ThoughtSpot's semantic layer, Snowflake semantic views or dbt semantic models, with MCP connectors for business context. ([thoughtspot.com/product/agents/spotter](https://www.thoughtspot.com/product/agents/spotter))
- **Who it is for.** BI users and business teams; Pro supports 25-1,000 users.
- **Pricing.** Essentials **$25/user/month**, Pro **$50/user/month** or **$0.10/credit**, Enterprise custom; AgentSpot Free and Fleet **$1,650/month**. One credit = one data fetch via Spotter or MCP; ThoughtSpot says it does not meter LLM tokens. ([thoughtspot.com/pricing](https://www.thoughtspot.com/pricing))
- **Versus Crosscheck.** Same as Cortex: semantic-layer grounding plus a governed query. The "one credit = one data fetch" meter is interesting because it prices *work*, not tokens - a model Crosscheck's per-run budget accounting already resembles internally.

### 7. BigQuery Conversational Analytics / Data Canvas
- **What it does.** Gemini in BigQuery: **Data Canvas** (a node graph for finding, joining, querying and visualising data by prompt), **conversational analytics** with configurable data agents (custom metadata, instructions, glossary terms, verified queries), and SQL/Python assistance. ([docs.cloud.google.com/bigquery/docs/conversational-analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics); [Data Canvas docs](https://docs.cloud.google.com/bigquery/docs/data-canvas))
- **Who it is for.** BigQuery users, from analysts to business users via Gemini Enterprise.
- **Pricing.** Data Canvas and SQL/Python code assist carry **no additional Gemini charge** on any BigQuery edition; queries bill as BigQuery jobs. Conversational analytics agent usage is **free until further notice** (billing was postponed on 2026-12-16); planned Data Cloud agent pricing is **$3/$20 per million input/output tokens**. ([Gemini for Google Cloud pricing](https://cloud.google.com/products/gemini/pricing); [Conversational Analytics API FAQ](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/frequently-asked-questions))
- **Versus Crosscheck.** Verified queries are the closest thing here to Crosscheck's evidence, but they are *pre-approved answers*, not an independent re-derivation of a new question. A verified query can only tell you the number matches what someone already decided; Crosscheck checks the arithmetic.

---

## 2. Data quality and observability

This category verifies **tables and pipelines**, not **answers**. Its unit is a dataset, a column or a pipeline; Crosscheck's unit is a claim about one number. That distinction is the category's whole competitive relevance.

### 8. Monte Carlo
- **What it does.** Data + AI observability: freshness/volume/schema monitors, lineage, anomaly detection, incident triage and root-cause analysis, plus ML observability and agent observability. ([montecarlo.ai pricing](https://www.montecarlodata.com/request-for-pricing))
- **Who it is for.** Data platform, reliability and analytics-engineering teams.
- **Pricing.** Credit-based, no public list price. Order forms reported by secondary sources: **$0.18/credit** on Start and **$0.28/credit** on Scale; a table monitor consumes 1.75 credits/day for the first 1,000 tables; AWS Marketplace lists a **$50,000/12-month** credit contract. Tiers: Start, Scale, Enterprise, Business Critical. ([Monte Carlo pricing page](https://www.montecarlodata.com/request-for-pricing); rates from [DataTrail](https://datatrail.ai/monte-carlo-pricing) and [dataobservability.ai](https://dataobservability.ai/monte-carlo-data-observability-pricing) (secondary, quoting order forms))
- **Versus Crosscheck.** Monte Carlo answers "is this table fresh, complete and shaped as expected?" - it never answers "is $97,653.58 the right net revenue?". It detects pipeline anomalies with ML thresholds; Crosscheck adjudicates a disagreement between two computations. They are complementary: a Monte Carlo alert is useful *context* for a Crosscheck run, not a substitute.

### 9. Great Expectations
- **What it does.** The Python data-validation framework: declarative Expectations (completeness, ranges, formats, uniqueness, referential rules) run against Pandas/Spark/SQL, producing Data Docs. GX Cloud, the hosted product, was acquired by FICO and is no longer publicly available (announced 2026-05-06; closed 2026-06-01). ([greatexpectations.io announcement](https://greatexpectations.io/blog/an-update-from-great-expectations/); [GX Cloud FAQs](https://greatexpectations.io/gx-cloud-faqs))
- **Who it is for.** Data engineers and Python teams.
- **Pricing.** **GX Core is free** under Apache-2.0. There is no public GX Cloud price to buy any more. ([greatexpectations.io](https://greatexpectations.io/))
- **Versus Crosscheck.** Expectations encode what you already believe about data; they cannot discover that a specific metric is wrong. A Crosscheck verifier could legitimately *call* a GX suite as one method - but GX alone is a rule engine, not a verification protocol.

### 10. Soda
- **What it does.** Data quality and observability built around data contracts: SodaCL checks, contract verification, Soda Cloud, profiling/metric monitoring, anomaly detection and AI-assisted authoring; checks run where the data lives. ([soda.io](https://soda.io); [docs.soda.io](https://docs.soda.io/))
- **Who it is for.** Data engineering teams moving tests left into CI.
- **Pricing.** Free for up to 3 datasets (request form); **Team $750/month**; Enterprise custom; usage metered in Soda Processing Units. Note: the pricing page was reportedly removed in November 2026, so prices are from the free-account page and Soda's guide. ([soda.io/request-free](https://soda.io/request-free); [UsagePricing summary](https://www.usagepricing.com/blueprint/soda) (secondary); [datatrail.ai](https://datatrail.ai/soda-pricing) (secondary))
- **Versus Crosscheck.** Contracts are a *precondition* discipline - "the data must satisfy this shape before anyone uses it". Crosscheck is a *postcondition* discipline on one answer. Contracts reduce the chance of bad input; they do not prove a number.

### 11. dbt tests
- **What it does.** Data tests (generic `unique`, `not_null`, `accepted_values`, `relationships`, plus singular SQL tests), unit tests on mock input rows (dbt 1.8+), model contracts and source freshness - all runnable in CI via `dbt test` / `dbt build`. ([docs.getdbt.com data tests](https://docs.getdbt.com/docs/build/data-tests); [unit tests](https://docs.getdbt.com/docs/build/unit-tests))
- **Who it is for.** Analytics engineers and data teams already modelling in dbt.
- **Pricing.** dbt Core is open source and free. dbt Cloud plans are listed from about **$100/user/month** for a team plan, Enterprise custom. ([dbt.com/pricing](https://dbt.com/pricing))
- **Versus Crosscheck.** The closest overlap is unit tests: expected vs actual output - a second computation. But they run on **mock rows for a model**, not on a live question, they do not adjudicate, and a green suite only proves the rules you thought of. dbt tests also need a dbt project; Crosscheck can verify an ad-hoc question against an existing SQLite/DuckDB warehouse.

### 12. Datafold
- **What it does.** Data diffing at the value level across databases, CI deployment testing on pull requests, data monitoring, migration conversion/validation, AI code review and an MCP server for agents. ([datafold.com/data-diff](https://www.datafold.com/data-diff); [docs.datafold.com deployment testing](https://docs.datafold.com/deployment-testing/how-it-works))
- **Who it is for.** Data platform and analytics-engineering teams.
- **Pricing.** **No public price**; custom quote based on users and tables monitored. ([datafold.com/pricing](https://datafold.com/pricing))
- **Versus Crosscheck.** This is the most technically similar product in the landscape: it independently computes two datasets and reports exact differing rows. But it compares *dataset versions* (prod vs staging) - it does not take a question, derive an answer two ways, adjudicate which derivation is wrong and issue a report. Crosscheck's receipt is closer to "prove the correction", Datafold's output is closer to "here is the blast radius of your PR". Datafold-style diffing is a good candidate for Crosscheck's third method.

---

## 3. LLM evaluation and verification

This category verifies **model outputs**, usually with another model. It is the closest to Crosscheck's adjudicator and the furthest from its verifier: a judge reads text and returns a score, while Crosscheck's verifier *executes* a second computation over data.

### 13. Braintrust
- **What it does.** Eval + observability for AI products: log traces, define scorers (code, `autoevals`, LLM-as-judge), run experiments, compare results, gate releases; built-in autoevals include Factuality, Semantic, Levenshtein, JSON and SQL scorers. ([braintrust.dev/pricing](https://www.braintrust.dev/pricing); [autoevals docs](https://docs.braintrust.dev/evaluate/autoevals); [LLM-as-a-judge](https://docs.braintrust.dev/evaluate/llm-as-a-judge))
- **Who it is for.** AI product and platform teams.
- **Pricing.** Starter **$0** (1 GB processed data, 10k scores, 14-day retention, unlimited users); Pro **$249/month** (5 GB, 50k scores, 30-day retention); Enterprise custom. Overages: $3/GB and $1.50/1k scores on Pro. ([braintrust.dev/pricing](https://www.braintrust.dev/pricing))
- **Versus Crosscheck.** Braintrust scores outputs; it does not establish that a number is correct. Its SQL scorer validates *syntax and semantics* of a query, not the result against an independent recomputation. An experiment record is trace-like evidence, but re-running it re-scores text - it does not re-execute a query against data and fail if the dataset hash changed.

### 14. LangSmith
- **What it does.** Tracing, offline and online evaluation, LLM-as-judge evaluators, datasets and experiments, annotation queues, and the LangSmith Agent Server for deploying LangGraph agents. ([docs.langchain.com/langsmith/evaluation](https://docs.langchain.com/langsmith/evaluation); [evaluation concepts](https://docs.langchain.com/langsmith/evaluation-concepts))
- **Who it is for.** Agent and LLM teams, especially in the LangChain ecosystem.
- **Pricing.** Developer **$0** (5k base traces/month, 1 seat); Plus **$39/seat/month** (10k traces); Enterprise custom; usage metered in LSUs at **$1/LSU**. ([langchain.com/pricing](https://www.langchain.com/pricing), as verified in this repo's earlier research on 2026-12-22)
- **Versus Crosscheck.** Online evaluators are the closest thing here to "verify in production", but they are judges sampling traffic - a heuristic quality signal, not a gate. LangSmith will happily store a bad number with a low score; Crosscheck refuses to publish it. LangSmith is also where a Crosscheck trace would naturally land if the team wanted OTel-style observability, so it is both competitor and integration target.

### 15. Guardrails AI
- **What it does.** A Python framework for input/output Guards built from validators (65 on the Hub at the time of research: PII, toxicity, ban lists, JSON/OpenAPI/SQL validity, provenance checks, etc.), plus structured generation. The private hub registry and hosted inference shut down on 2026-08-25; validators now install from PyPI as `guardrails-ai-<name>`. ([github.com/guardrails-ai/guardrails](https://github.com/guardrails-ai/guardrails); [guardrailsai.com/hub](https://guardrailsai.com/hub); [HUB_UPDATE.md](https://github.com/guardrails-ai/guardrails/blob/main/HUB_UPDATE.md))
- **Who it is for.** AI engineers who need to constrain model output before it reaches a user or another system.
- **Pricing.** Open-source library, free; validators are PyPI packages. No per-call fee. (A 2026 acquisition by Harvey is reported by [issoh.co.jp](https://www.issoh.co.jp/tech/details/19207) (secondary); I could not confirm it on an official Guardrails page, so treat it as unverified.)
- **Versus Crosscheck.** Validators are single-pass checks on a string - "is it valid SQL?", "does it contain PII?" - not a second execution over data. A `valid_sql` validator can pass a query that returns the wrong number. Crosscheck's verifier is an execution with a different method, and its adjudicator only rules after seeing artifacts. Guardrails is a component Crosscheck could use (e.g. to validate the analyst's output schema), not a competitor.

### 16. Galileo (now Splunk Agent Observability)
- **What it does.** Agent observability, evaluation and runtime guardrails, with small purpose-built judge models (Luna, now Eval-G1) and preset agent evaluators such as tool-selection quality and action completion. Cisco completed the Galileo acquisition in May 2026 and it is sold as Splunk Agent Observability. ([galileo.ai/pricing](https://galileo.ai/pricing) redirects to Splunk; [Splunk Agent Observability pricing](https://www.splunk.com/en_us/products/pricing.html#agent-observability); [Splunk product page](https://www.splunk.com/en_us/products/agent-observability.html))
- **Who it is for.** AI/ML and platform teams, now increasingly Splunk Observability customers.
- **Pricing.** From **$100/month per 1.2 million spans annually**, including 500M Eval-G1/Luna tokens and 5 fine-tuning runs/year; Splunk Observability Cloud editions (Free up to 15 hosts, Essentials $95/host, Premier $150/host) and self-hosted by quote. ([flowtools summary](https://www.flowtools.co/galileo) (secondary); [evalsreview](https://evalsreview.com/tools/galileo) (secondary))
- **Versus Crosscheck.** Judge-model evaluation plus guardrails. The judge is a model reading outputs; it has no query access and no dataset hash. Crosscheck's adjudicator must be grounded in artifacts precisely because a Galileo-style judge is not.

### 17. Arize Phoenix
- **What it does.** Open-source, OpenTelemetry-native AI observability and evaluation: tracing, datasets/experiments, LLM-as-judge and code evaluators, pre-built evaluators for faithfulness, correctness, document relevance, tool selection, etc. The managed version is Arize AX. ([arize.com/docs/phoenix](https://arize.com/docs/phoenix); [Phoenix evals](https://docs.arize.com/phoenix/evaluation/llm-evals))
- **Who it is for.** AI engineers who want local-first tracing and evals.
- **Pricing.** Phoenix is free to self-host under the Elastic License 2.0; Arize AX has a free tier plus paid Pro and Enterprise tiers. ([arize.com/pricing](https://arize.com/pricing/); [Phoenix docs](https://arize.com/docs/phoenix))
- **Versus Crosscheck.** Same eval pattern as Braintrust/LangSmith, but with a strong open-source, local-first adoption lesson: a free, single-binary product that runs anywhere is how infrastructure wins developer trust. Crosscheck's offline deterministic policy already has that property - it should be marketed as such, not hidden.

### 18. Patronus AI Lynx
- **What it does.** An open hallucination-detection judge model for RAG (8B and 70B variants, HaluBench benchmark, 8 hallucination types including calculation errors and CoT hallucinations). Patronus's hosted evaluation platform - API, SDKs, evaluators, Lynx as a product - is now retired; Lynx remains a research model on Hugging Face and the company describes itself as a research lab building training data and simulated environments. ([docs.patronus.ai Lynx](https://docs.patronus.ai/docs/research_and_differentiators/Lynx/base); [patronus.ai](https://patronus.ai))
- **Who it is for.** Historically RAG builders; now researchers.
- **Pricing.** The Lynx model is openly available on Hugging Face; the commercial eval platform is no longer sold. ([Hugging Face Lynx 8B](https://huggingface.co/PatronusAI/Patronus-Lynx-8B-Instruct))
- **Versus Crosscheck.** A judge that checks an answer against retrieved context - useful for "did the model invent a fact?", blind to "is the arithmetic right?". Its retirement is a useful market signal: a standalone judge model is hard to sustain as a product, which is why Crosscheck should be a protocol with receipts rather than another judge.

### 19. Cleanlab Trustworthy Language Model (TLM)
- **What it does.** Returns a response plus a 0-1 trustworthiness score for any LLM's output. The score comes from uncertainty estimation combining self-reflection, consistency across sampled responses and token probabilities; it can score an existing model's answer without changing the prompt. ([cleanlab.ai/tlm](https://cleanlab.ai/tlm); [TLM docs](https://help.cleanlab.ai/tlm/))
- **Who it is for.** Enterprises needing a reliability signal on RAG, extraction, tagging and tool calls.
- **Pricing.** Commercial API; no public price list was verified in this research. ([cleanlab.ai](https://cleanlab.ai))
- **Versus Crosscheck.** This is the sophisticated version of exactly what Crosscheck argues against: sampling the *same* model multiple times and calling the agreement a confidence score. It is cheap and general, but it cannot tell you the query was wrong - only that the model is uncertain. Crosscheck requires a different *method* and executes it on data. Cleanlab is a good baseline to cite in the pitch: "consistency is not verification".

---

## 4. Agent frameworks (brief)

Frameworks provide orchestration, state and guardrails - not acceptance criteria. LangGraph (checkpointing, human-in-the-loop), CrewAI (role-based crews), AG2/AutoGen (group chat), Mastra (TypeScript agents) and the OpenAI Agents SDK (handoffs, guardrails, sessions, tracing) all make it easy to build a multi-agent loop; none ships a protocol that decides when a numeric claim is acceptable. That is Crosscheck's layer. The detailed framework comparison is in [`competitors.md`](competitors.md); framework links: [LangGraph](https://github.com/langchain-ai/langgraph), [CrewAI](https://crewai.com), [AG2](https://docs.ag2.ai/latest/docs/home/quickstart), [Mastra](https://mastra.ai), [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/).

---

## 5. Market signals from the 2026 landscape

1. **Consolidation is the norm for point tools.** Galileo -> Splunk/Cisco; GX Cloud -> FICO; Humanloop -> Anthropic; W&B -> CoreWeave; Guardrails AI reportedly -> Harvey. Standalone eval/validation vendors are being absorbed into observability or model companies. A hackathon project should assume it will be a feature or a protocol, not a standalone platform.
2. **Consumption pricing everywhere.** DBUs (Databricks), AI/platform credits (Snowflake), data-fetch credits (ThoughtSpot), scores and GB (Braintrust), credits per monitor (Monte Carlo). Buyers are used to metered AI. Crosscheck's per-run budgets and event log already fit this shape.
3. **"Trust" is the default marketing word.** Hex says "trusted data exploration"; Databricks says "trusted, governed answers"; ThoughtSpot sells "answers you can trust". Almost nobody defines a falsifiable acceptance test. That is Crosscheck's opening: define acceptance, then measure it.
4. **Evaluation is judge-shaped.** Braintrust, LangSmith, Galileo, Phoenix and Cleanlab all verify with models scoring models. The known failure - a judge shares the model's blind spots - is precisely the one Crosscheck's method-diversity rule addresses.
5. **Data quality is pipeline-shaped.** Monte Carlo, GX, Soda, dbt and Datafold verify tables, contracts and diffs. None verifies an *answer to a question*. The answer level is unowned.
6. **Analytics agents are answer-shaped but not verification-shaped.** They optimise coverage, fluency and governed context. A wrong join is still a confident chart. The gap between "generated SQL" and "defensible number" is the product.

---

## 6. The three questions

### 6.1 Where Crosscheck genuinely differentiates

**1. Method diversity is a protocol invariant, not a prompt or a setting.**
Every other product lets you choose a judge, write a test or configure a check. Crosscheck *rejects* a verifier that repeats the analyst's method. The closest analogues in the entire landscape are Datafold's data diff (two computations of two datasets) and dbt unit tests (expected vs actual on mock rows) - neither is per-question, and neither enforces that the second computation use a different method. This is the most defensible idea in the project because it is a *rule about the process*, not a model capability.

**2. Nothing is published when verification fails.**
Analytics agents always answer; eval tools always store and score; guardrails block only on policy. Crosscheck's terminal `ESCALATED` state - the run ends and publishes nothing - is a genuinely unusual product decision. It makes the system honest by construction, and it gives the user a meaningful three-way outcome (accepted / disputed / escalated) rather than a confidence percentage.

**3. The receipt proves the correction, not just the answer.**
Re-executing the rejected attempt and the adjudicator's ruling, and failing when the dataset hash changes, is stronger than a trace, a run artifact or a diff report. Braintrust/LangSmith records are not designed to be re-executed by a third party; Datafold's diff is re-runnable but has no answer-level seal. If Crosscheck makes the receipt portable and signed, this becomes infrastructure (§6.3, item 4).

**4. Adjudication produces a culprit and a targeted critique, not a score.**
Eval platforms return a number; data-quality tools return failing rows; Crosscheck returns "your join fanned out refunds, here is the evidence, pre-aggregate first". That loop - failure -> diagnosis -> retry with a specific correction - is closer to a senior analyst's review than to any product in this landscape.

**5. Per-question verification without pipeline instrumentation.**
Crosscheck can verify an ad-hoc question against an existing warehouse (SQLite/DuckDB today) read-only. Monte Carlo needs pipelines and metadata; dbt tests need a dbt project; GX/Soda need suites; Datafold needs dataset versions. The ad-hoc, no-instrumentation path is a real wedge for analysts - the README's Maya persona - if the connectors exist.

**6. Honest scope.**
Refusing unverifiable questions (rankings, trends, rates, relative dates) instead of answering them as some other number is rare. Most agents are optimised for helpfulness and will produce something. Crosscheck's refusal is a feature only if the user experience makes it feel like a trusted colleague saying "I can't check that", not a wall.

**How defensible is this?** The *idea* is copyable in weeks; the *protocol, artifact/evidence model, receipt format and accumulated dispute dataset* are not. The moat is distribution plus the receipt as a standard, not secrecy. Crosscheck should not rely on "we have two agents" - CrewAI has that - but on "we have an acceptance rule and a proof".

### 6.2 Where it is indistinguishable from existing tools

**1. The answer surface.**
Question -> generated SQL -> table/chart -> prose explanation. That is Hex, Julius, Genie, Cortex, Spotter and Data Canvas. A judge watching a Crosscheck demo for 60 seconds sees a notebook-style answer with a number and some text. Unless the dispute is on screen, it looks like a cheaper Julius.

**2. Trust language.**
"Verified", "trusted", "governed", "evidence" are used by every vendor. Without a published benchmark, "verified" is indistinguishable from marketing.

**3. Observability and replay.**
An append-only event log, SSE stream, run history and replay are table stakes - LangSmith, Phoenix, Braintrust and Galileo all have richer versions. The event-sourcing is good engineering, not differentiation.

**4. Multi-agent theatre.**
Analyst/verifier/adjudicator maps visually onto CrewAI crews, AG2 group chat or a LangGraph supervisor. The difference is the typed state machine and invariants, which a screenshot does not show.

**5. LLM-as-judge adjudication.**
If the adjudicator is an LLM reading artifacts and writing prose, it is a judge - the same pattern as Braintrust, LangSmith, Galileo and Phoenix - unless the ruling is constrained by deterministic evidence (row counts, hashes, both computed values) and validated. The current design is grounded in artifacts, but the *output* is still a model's prose.

**6. Receipt vs audit log.**
A hash-chained JSON with artifact hashes resembles a dbt `manifest.json` + `run_results.json`, an MLflow run, a Datafold PR comment or a generic lineage record. The distinction only lands if a third party can verify it without Crosscheck's database - i.e. signed, schema'd, self-contained.

**7. Data connectivity and semantic context.**
Hex, Databricks, Snowflake, ThoughtSpot and BigQuery have semantic layers, governance and dozens of connectors. Crosscheck has SQLite/CSV/DuckDB. In front of a real buyer, this gap is visible immediately, and no protocol claim compensates for "it can't reach my warehouse".

**8. The refusal behaviour.**
Analytics agents also ask clarifying questions and refuse out-of-scope requests. Crosscheck's strictness is sharper, but not categorically new.

### 6.3 Five concrete things Crosscheck should add or emphasise

**1. Publish a falsifiable accuracy benchmark - catch rate, false-accept rate, cost and latency - and put it in the README.**
This is the single highest-leverage addition. Build a suite of seeded questions over the demo warehouses with deliberately injected bugs (join fan-out, wrong grain, double-counted refunds, timezone boundary, append-only history, null semantics, duplicate keys, rounding), each with a known correct answer. Report: (a) the share of wrong first answers that Crosscheck catches, (b) the share of correct answers it wrongly disputes (false-accept is the dangerous one - a wrong number accepted is worse than no answer), (c) median extra latency and model calls per verified answer, (d) the single-method baseline for comparison. Why it wins: every competitor in §1 and §3 claims trust; none of them publishes an answer-level error-catch rate. It also makes the pitch one sentence: "single-agent analysts get X% of these wrong; we accept only Y% of wrong numbers, and here is the receipt." The repo already has `docs/BENCHMARK.md` and `scripts/bench.py` - extend them rather than inventing a new surface. Cite the methodology explicitly, and include the adversarial cases where the two methods *agree* and are both wrong (see item 3).

**2. Make method independence a first-class, inspectable artifact - and add a third method when the two disagree.**
Today independence is enforced by the protocol, but a user sees only "SQL vs recompute". Add a method registry with declared method IDs and an *independence report* on the receipt: which query/artifacts each method consumed, whether they share any input beyond the raw dataset, and what class of error each method is blind to. Then, on `DISPUTED`, before or alongside the adjudicator, run a third tie-breaking method (e.g. an aggregate reconciliation to an invariant total, a Datafold-style diff against the prior accepted value, or a row-count/grain invariant). Why it wins: this is the moat made visible. It also addresses the honest weakness that two methods can share a blind spot - a third invariant is the only structural answer, whereas an adjudicator LLM is not. Keep the existing test that rejects a verifier repeating the analyst's method; add tests that reject shared subqueries and shared intermediate artifacts.

**3. Harden adjudication and abstention: typed rulings, deterministic pre-checks, and a path for "both methods may be wrong".**
Define a machine-readable ruling schema (`culprit`, `method`, `evidence_refs`, `expected`, `observed`, `critique`, `confidence`), run deterministic checks before the LLM writes prose (row counts, hashes, both values, join multiplicity), and calibrate the accept tolerance (one cent is a policy, not a law - document it). Add an explicit outcome for "methods disagree but neither artifact is trustworthy" that escalates instead of picking a winner. Measure adjudicator accuracy against the seeded-bug suite from item 1. Why it wins: competitors' judges are ungrounded; Crosscheck's credibility depends on the adjudicator being *more* than a judge. It also protects against the worst failure mode - confidently accepting the wrong method.

**4. Ship signed, portable receipts with CI and MCP distribution - make the receipt a standard, not a screen.**
Sign receipts (Ed25519), publish a JSON schema and a standalone `crosscheck verify` that needs no server or database, and emit a GitHub Action that fails a PR when a receipt does not verify. Export an OpenTelemetry/OpenLineage view for teams that already have observability, and keep the MCP `verify_receipt` tool as the distribution wedge: other agents call Crosscheck to verify a number instead of guessing. Why it wins: it turns Crosscheck from an app into infrastructure, differentiates from dashboard-bound eval tools (Braintrust, LangSmith, Galileo), and matches how data teams actually adopt controls - in CI. It also creates a network effect: every embedded receipt is a Crosscheck advertisement. Adjacent standards worth aligning with: [in-toto](https://in-toto.io), [Sigstore](https://www.sigstore.dev), [OpenLineage](https://openlineage.io).

**5. Go warehouse-native and continuous: real connectors, scheduled re-verification, and drift alerts with a visible cost per verified answer.**
Add Snowflake, BigQuery, Databricks and Postgres read-only connectors plus dbt semantic-layer support, then let a verified question be re-run on a schedule: if the same question no longer reproduces, alert (Slack/webhook) with the receipt diff. Surface the "verification tax" - extra seconds and cents per accepted answer - in the run summary. Why it wins: without connectors, §1 and §2 products win on day one by default; with them, Crosscheck is the only tool that can say "this metric was verified on Monday and no longer reproduces today" - a capability no analytics agent or data-quality monitor has at the answer level. The cost line also answers the obvious buyer objection before it is asked, and mirrors the consumption pricing the market has already accepted (§5).

**Positioning sentence to emphasise throughout:** Crosscheck is not another analytics agent; it is the verification layer an analytics agent calls. Competing with Hex/Julius on the answer surface is a losing fight against better-funded notebooks. Competing on "the number is accepted only if a second method reproduces it, and here is a receipt" is a category of one.

---

## Sources

All URLs were read or returned in search during this research on 2026-12-23 unless a different date is stated. Vendor pages are primary; pages marked (secondary) report on vendor pricing or features.

**AI analytics agents**
- Hex pricing: https://hex.tech/pricing/
- Julius pricing: https://julius.ai/pricing · https://saaspic.com/tools/julius-ai/ (secondary) · https://aistackguides.com/blog/julius-ai-pricing-2026 (secondary) · https://aitrendtool.com/tools/julius-ai (secondary)
- Apple Numbers assistant: https://xlinexcel.com/numbers-intelligent-assistant (secondary) · Numbers Station: https://www.numbersstation.ai/
- Databricks Genie: https://www.databricks.com/product/pricing/genie · https://docs.databricks.com/aws/en/genie/consumption-guide · https://docs.databricks.com/aws/en/genie/monitor-cost
- Snowflake Cortex: https://docs.snowflake.com/en/user-guide/snowflake-cortex/pricing · https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst · https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents · https://agentsql.com/blog/snowflake-cortex-analyst-pricing (secondary) · https://www.getdot.ai/blog/snowflake-intelligence (secondary)
- ThoughtSpot Spotter: https://www.thoughtspot.com/pricing · https://www.thoughtspot.com/product/agents/spotter
- BigQuery: https://docs.cloud.google.com/bigquery/docs/conversational-analytics · https://docs.cloud.google.com/bigquery/docs/data-canvas · https://cloud.google.com/products/gemini/pricing · https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/frequently-asked-questions

**Data quality and observability**
- Monte Carlo: https://www.montecarlodata.com/request-for-pricing · https://datatrail.ai/monte-carlo-pricing (secondary) · https://dataobservability.ai/monte-carlo-data-observability-pricing (secondary)
- Great Expectations: https://greatexpectations.io/blog/an-update-from-great-expectations/ · https://greatexpectations.io/gx-cloud-faqs · https://greatexpectations.io/pricing · https://greatexpectations.io/
- Soda: https://soda.io · https://soda.io/request-free · https://docs.soda.io/ · https://www.usagepricing.com/blueprint/soda (secondary) · https://datatrail.ai/soda-pricing (secondary)
- dbt tests: https://docs.getdbt.com/docs/build/data-tests · https://docs.getdbt.com/docs/build/unit-tests · https://dbt.com/pricing
- Datafold: https://datafold.com/pricing · https://www.datafold.com/data-diff · https://docs.datafold.com/deployment-testing/how-it-works

**LLM evaluation and verification**
- Braintrust: https://www.braintrust.dev/pricing · https://docs.braintrust.dev/evaluate/autoevals · https://docs.braintrust.dev/evaluate/llm-as-a-judge · https://docs.braintrust.dev/plans-and-limits
- LangSmith: https://docs.langchain.com/langsmith/evaluation · https://docs.langchain.com/langsmith/evaluation-concepts · https://www.langchain.com/pricing
- Guardrails AI: https://github.com/guardrails-ai/guardrails · https://guardrailsai.com/hub · https://github.com/guardrails-ai/guardrails/blob/main/HUB_UPDATE.md · https://www.issoh.co.jp/tech/details/19207 (secondary, acquisition report)
- Galileo / Splunk: https://galileo.ai/pricing · https://www.splunk.com/en_us/products/pricing.html#agent-observability · https://www.splunk.com/en_us/products/agent-observability.html · https://evalsreview.com/tools/galileo (secondary) · https://www.flowtools.co/galileo (secondary)
- Arize Phoenix: https://arize.com/docs/phoenix · https://docs.arize.com/phoenix/evaluation/llm-evals · https://arize.com/pricing/
- Patronus Lynx: https://docs.patronus.ai/docs/research_and_differentiators/Lynx/base · https://patronus.ai · https://huggingface.co/PatronusAI/Patronus-Lynx-8B-Instruct · https://arxiv.org/abs/2407.08488
- Cleanlab TLM: https://cleanlab.ai/tlm · https://help.cleanlab.ai/tlm/ · https://github.com/cleanlab/tlm

**Frameworks and adjacent standards**
- LangGraph: https://github.com/langchain-ai/langgraph · CrewAI: https://crewai.com · AG2: https://docs.ag2.ai/latest/docs/home/quickstart · Mastra: https://mastra.ai · OpenAI Agents SDK: https://openai.github.io/openai-agents-python/
- in-toto: https://in-toto.io · Sigstore: https://www.sigstore.dev · OpenLineage: https://openlineage.io
