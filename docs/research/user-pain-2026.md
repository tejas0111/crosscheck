# User pain 2026: what fintech and enterprise data teams need from an AI analytics agent

*Research memo for the Crosscheck product team · 23 December 2026*

---

## Executive summary

- The market no longer has an "AI can't write SQL" problem. It has a **trust** problem. dbt's 2026 survey finds **83%** of data teams now rank trust as a priority (up from 66% in 2025) and **71%** are worried about hallucinated or incorrect data reaching stakeholders - while only **24%** prioritise AI for the pipeline controls that would catch it ([dbt Labs](https://www.getdbt.com/resources/state-of-analytics-engineering-2026)).
- The benchmark-to-production gap is the real story. A system that scores **91.2%** on Spider 1.0 solves **21.3%** of Spider 2.0 enterprise tasks ([Lei et al., ICLR 2025](https://arxiv.org/abs/2411.07763)), and on a real 1,400-table warehouse a Turing Award winner measured roughly **10%** ([Recce / Stonebraker](https://blog.reccehq.com/benchmarks-lie-what-a-turing-award-winner-found-when-he-tested-text-to-sql-on-real-data)). The failure mode is not a syntax error. It is SQL that runs and returns a plausible wrong number.
- Crosscheck's core idea - a number is published only after an independent method reproduces it - targets the most expensive failure class (join fan-out, double counting, point-in-time aggregation). Its gaps are the ones that decide a pilot: **warehouse connectivity, identity and access control, governed metric definitions, and an evaluation that proves accuracy on the customer's own data.**

---

## Method and limits

This is desk research from public sources, done in December 2026. I preferred primary sources (the survey itself, the paper, the regulation, the engineering blog) over summaries. Three limits matter when reading it:

- **Survey data is self-reported and often vendor-sponsored.** dbt Labs sells analytics tooling; Atlan sells a data catalog. Their numbers are useful as directional signals of what practitioners say, not as independent measurement.
- **Benchmarks are dated and optimistic.** Spider and BIRD use clean schemas and short queries. The enterprise-gap findings are the more relevant evidence, and they point the same way.
- **Regulatory statements are descriptive, not legal advice.** Crosscheck is not certified against any framework, and nothing here should be read as a compliance claim.

---

## 1. The five most painful problems

### 1.1 The number is confidently wrong, and the SQL looks right

This is the dominant failure. It is not that the agent fails to answer; it is that it answers, formats the result nicely, and the number is wrong in a way only an expert would catch.

**Evidence**

- In a study of four production text-to-SQL techniques across Spider and BIRD with GPT-3.5 and GPT-4o, **37.3% of generated queries contained errors**. The authors catalogue **29 error types in 7 categories**; semantic errors - wrong table, wrong projection, wrong join column, missing `DISTINCT`, misaligned aggregation - were the largest bucket at **30.9%**, with format errors at 26.0%. Repair attempts fixed 10.9-23.3% of errors while introducing **5.3-40.1% more** ([Shen et al., arXiv:2501.09310](https://arxiv.org/abs/2501.09310)).
- Spider 2.0 is built from 632 real enterprise workflows, with databases often exceeding 1,000 columns and living in BigQuery or Snowflake. The best agent framework at publication solved **21.3%**, versus **91.2%** on Spider 1.0 and **73.0%** on BIRD ([Lei et al., arXiv:2411.07763](https://arxiv.org/abs/2411.07763)).
- On MIT's 1,400-table Oracle warehouse, leading LLMs and agents scored about **10%**; even handing them the `FROM` clause and join keys only raised it to about **30%** ([Recce, summarising Stonebraker](https://blog.reccehq.com/benchmarks-lie-what-a-turing-award-winner-found-when-he-tested-text-to-sql-on-real-data)).
- Human performance on BIRD is reported at **92.96%**, while top systems on the dev leaderboard sit in the high 70s ([BIRD](https://bird-bench.github.io)). Even on the friendly benchmark, the last 15 points to human level are the hard ones.
- dbt Labs: **71%** of respondents are concerned about hallucinated or incorrect data reaching stakeholders ([dbt Labs](https://www.getdbt.com/resources/state-of-analytics-engineering-2026)).

**Why it hurts more in 2026.** A wrong dashboard number gets caught because someone compares it with last month's dashboard. A wrong agent answer arrives in a Slack thread with a confident explanation and nothing to compare it against. The classic errors are exactly the ones that survive a code review: a join that fans out rows, `COUNT(*)` counting joined rows instead of entities, and summing an append-only subscription history at a point in time.

**So what for Crosscheck.** This is the wedge. It is the one problem Crosscheck addresses structurally - with a second method - rather than by asking the model to be more careful.

---

### 1.2 The number cannot be reconstructed or defended afterwards

The artefact people actually share is a screenshot or a sentence. There is no query, no dataset version, no method, no owner, and no way to tell whether the number changed because the business changed or because a pipeline did.

**Evidence**

- dbt Labs: trust is now the top strategic priority at **83%** (66% in 2025), yet **41%** still cite ambiguous data ownership as a challenge and poor data quality remains the most frequently reported obstacle ([dbt Labs](https://www.getdbt.com/resources/state-of-analytics-engineering-2026)).
- Atlan: **84%** of organisations are invested in AI but only **17%** say it is operationalised and driving business value; **45%** say hallucinations undermine their confidence in LLMs ([Atlan](https://atlan.com/know/state-of-enterprise-data-ai-2025)).
- Stripe's Ledger exists because money movement needs an "immutable and auditable log" that can be explained to "internal customers and external auditors", with **99.9999% explainability** of money movement ([Stripe Engineering](https://stripe.dev/blog/ledger-stripe-system-for-tracking-and-validating-money-movement)).

**Why it hurts.** When a board member, a customer, or a regulator asks "where did $4.2M come from?", the honest answer is usually "Maya ran it again". That is not a defensible position for any number that leaves the building, and it gets worse when the person who ran it has left.

**So what for Crosscheck.** This is Crosscheck's strongest structural fit. The event log, artifacts, and re-executable receipt are a real answer to this problem, not a demo trick.

---

### 1.3 Two teams, two correct numbers, one metric name

Definition drift is the quiet killer. Sales says revenue is $4.2M, Finance says $3.8M, the warehouse says $4.0M. Nobody is lying; they are using different definitions, timeframes, or sources.

**Evidence**

- Atlan: **97%** of organisations have context gaps across definitions, quality, and trust; **26%** report inaccurate AI responses stemming from a lack of business context; the average organisation faces **2.69** context gaps and **56%** report three or more ([Atlan](https://atlan.com/know/state-of-enterprise-data-ai-2025)).
- Monzo - 100+ teams contributing to **12,000+ dbt models** - rebuilt its warehouse around formal, governed "interfaces" because implicit cross-team dependencies meant "one team's modelling choices rippled across the entire warehouse". They explicitly note that AI-assisted coding makes it easier for everyone to contribute, increasing the need for enforced standards ([Monzo Engineering](https://monzo.com/blog/a-meshy-approach-to-data)).
- The dbt Semantic Layer exists precisely to encode metrics, entities, and dimensions once, so that consumers get the certified definition rather than a re-derivation ([dbt docs](https://docs.getdbt.com/docs/build/semantic-models)).

**Why it hurts.** An LLM resolves "revenue" from the schema it sees plus whatever is in the prompt. It has no notion of the certified definition, its owner, or its version - and unlike a human analyst, it never says "I used the Finance definition, not the Sales one". Two different correct-looking numbers then both arrive with authority.

**So what for Crosscheck.** This is the biggest conceptual gap. Independent methods verify that a computation is *reproducible*, not that the definition is *right*. If both methods encode the same wrong definition, they agree, and the protocol accepts.

---

### 1.4 Access control and data exposure block deployment

Analytics agents are a new principal with warehouse access. Security teams know it, and it is the first thing they stop.

**Evidence**

- Atlan: **52%** cite security and access to sensitive data as a top concern for AI implementation ([Atlan](https://atlan.com/know/state-of-enterprise-data-ai-2025)).
- The EU AI Act requires high-risk systems to record events over their lifetime (Article 12) and to be designed for accuracy, robustness, and cybersecurity (Article 15), applying from 2 December 2027 for Annex III systems ([Article 12](https://artificialintelligenceact.eu/article/12/), [Article 15](https://artificialintelligenceact.eu/article/15/), [Article 113](https://artificialintelligenceact.eu/article/113/)).
- Fintech data is entitlement-heavy by nature: a support agent, a risk analyst, and a finance partner are not allowed to see the same rows. Plaid's own account of data quality centres on connection success, freshness, and uptime because the product *is* the data delivery ([Plaid](https://plaid.com/blog/data-quality-drives-better-fintech-experiences)).

**Why it hurts.** If the agent runs as a service account, it can show an analyst data they are not entitled to. If it caches artifacts, those artifacts become a second copy of the data with its own retention and access problem. Either one fails a security review before the pilot starts.

**So what for Crosscheck.** Sandboxing is already thoughtful (read-only, allowlist, row and time limits), but the identity model is a single shared bearer token. That is fine for a demo and a hard stop for a bank.

---

### 1.5 The audit-evidence burden is rising faster than the tooling

"We used an AI agent" is not a control description. Auditors and examiners want to know what went in, what came out, what version, who reviewed it, and whether it can be reproduced.

**Evidence**

- **EU AI Act.** Article 12 requires automatic event logging over the system's lifetime, recording the reference database checked against, the input data behind a match, and the humans involved in verification. Article 15 requires declared accuracy metrics and robustness measures. High-risk Annex III obligations apply from **2 December 2027** ([Article 12](https://artificialintelligenceact.eu/article/12/), [Article 15](https://artificialintelligenceact.eu/article/15/), [Article 113](https://artificialintelligenceact.eu/article/113/)).
- **SEC.** The Division of Examinations' FY 2026 priorities name automated investment tools, AI technologies, and trading algorithms as examination areas, including whether representations about AI are accurate and whether controls align with disclosures ([SEC](https://www.sec.gov/files/2026-exam-priorities.pdf); summary: [Harvard Law School Forum](https://corpgov.law.harvard.edu/2026/01/04/2026-sec-division-of-examinations-priorities)).
- **PCAOB / SOX.** Auditors must obtain sufficient appropriate evidence about IT-dependent controls and key reports under AS 2201; the PCAOB has spoken publicly about AI and audit quality within those existing standards rather than announcing a separate bar ([AS 2201](https://pcaobus.org/oversight/standards/auditing-standards/details/AS2201); [PCAOB speech](https://pcaobus.org/news-events/speeches/speech-detail/ai-and-the-pursuit-of-audit-quality--a-regulatory-perspective)).
- **Model risk.** SR 11-7 has been the reference frame banks apply to models; the agencies issued revised model-risk guidance in April 2026 as SR 26-2 ([SR 11-7](https://federalreserve.gov/bankinforeg/srletters/sr1107.pdf); [SR 26-2](https://federalreserve.gov/supervisionreg/srletters/sr2602.pdf)).

**Why it hurts.** Regulation is asking for the exact thing that is hardest to produce after the fact: a record of the method, the data, and the human judgement behind a number. Most AI analytics tools produce a chat transcript.

**So what for Crosscheck.** The event-sourced design is a genuine head start, but a hash chain in a local SQLite file is not yet audit evidence. Retention, signatures, external anchoring, and a control mapping are the missing pieces.

---

## 2. Where Crosscheck stands

### 2.1 Summary

| Problem | Crosscheck's posture |
| --- | --- |
| 1.1 Confidently wrong number | **Addresses** the arithmetic/aggregation class; **partly** covers scope and shared blind spots; **ignores** upstream data correctness |
| 1.2 Can't reconstruct or defend | **Addresses** strongly at the run level; **partly** at the organisational level |
| 1.3 Definition drift | **Mostly ignores** the organisational problem; **partly** supports definition-as-code |
| 1.4 Access control | **Partly** - sandbox yes, identity model no |
| 1.5 Audit evidence | **Partly** - right shape, missing the legal and operational wrapper |

### 2.2 Per problem

**1.1 Wrong numbers - addressed, with a real caveat.**
Crosscheck requires a second method: the analyst writes SQL, the verifier re-derives the number row by row in Python, and the protocol refuses a verifier that repeats the analyst's method. A claim that does not match its artifact is corrected by the protocol, not trusted from prose. Disagreement is adjudicated on artifacts, retried with a targeted critique, and - if unresolved - escalated with no published answer. The shipped demo cases are exactly the industry's classic hazards: refund join fan-out, `COUNT(*)` on joined rows, an inflated AOV numerator over an inflated denominator, and MRR summed over an append-only history.
The caveats are important. It covers four metrics across two metric packs (revenue, order count, AOV, MRR). The verifier is structurally independent but not organisationally independent - the repo's own FAQ says so ([docs/FAQ.md](../FAQ.md)). And if both methods share the same wrong business definition, the protocol will happily accept the wrong answer. It also cannot verify rankings, trends, rates, relative dates, or groupings other than segment; it refuses them.

**1.2 Defensibility - addressed at the run level.**
Every step is a hash-chained event; artifacts are content-addressed; the receipt re-executes both the accepted and the rejected methods and checks the dataset hash; runs can be replayed and resumed. This is a better evidence trail than any chat-based analytics tool I found.
What is missing is the organisational wrapper: no signature or external timestamp on a receipt, no record of which human asked or approved, no retention policy, and no link to the dbt/warehouse lineage that produced the input tables.

**1.3 Definitions - mostly ignored.**
A metric can be declared once in code (`register_metric`), with a label, unit, two methods, and keywords, and the planner routes a dataset to a metric pack by its tables. That is definition-as-code, which is a useful primitive.
But there is no governed catalog, no owner, no version, no diff, and no way to check the agent's definition against the company's certified one. The honest summary: Crosscheck can verify that a number is internally consistent, not that it is the number the business means.

**1.4 Access control - partly.**
The SQL sandbox is read-only with an allowlist and row/time limits; agents have no filesystem tool; secrets are never logged; there is an optional bearer token, rate limiting, security headers, and a strict CSP.
But there is one shared token rather than user identity, no SSO/SCIM, no RBAC, no row- or column-level entitlements, no PII redaction in stored artifacts, and a single-tenant SQLite store. The product spec lists multi-tenancy as out of scope ([docs/PRODUCT_SPEC.md](../PRODUCT_SPEC.md)).

**1.5 Audit evidence - partly.**
The shape maps well to Article 12: automatic logs, a reference database (the dataset hash), the input data behind a match (SQL text and result rows as artifacts), and a human verification path (the `ESCALATED` terminal state). Crosscheck makes no compliance claim, and the existing research memo already says so ([ai-act-record-keeping.md](ai-act-record-keeping.md)).
Missing for a real audit: externally anchored hashes, WORM retention, signed receipts, documented intended purpose and accuracy declaration, human-oversight design, post-market monitoring, and a control mapping an auditor would accept.

**The one-paragraph verdict.** Crosscheck is strong on "the number was computed wrong", medium on "the number can be defended later", and weak on "the number means the right thing" and "the right person is allowed to see it". The first is the demo. The last two decide the pilot.

---

## 3. What a data lead needs to see before piloting

The buyer is not asking "is the AI good?". They are asking "can I defend this decision to my CISO, my CFO, and my auditor if it goes wrong?". The five areas below are the ones that come up in every serious evaluation, with the minimum bar I would expect.

### 3.1 Integrations

| Need | Minimum to pass | Nice to have | Evidence of why |
| --- | --- | --- | --- |
| Read-only warehouse access | Snowflake, BigQuery, Databricks, or Postgres via a read-only role; no export step | dbt Cloud, Redshift, Trino | Enterprise text-to-SQL work happens in Snowflake/BigQuery-scale warehouses ([Spider 2.0](https://arxiv.org/abs/2411.07763)); Monzo's estate is dbt-centric ([Monzo](https://monzo.com/blog/a-meshy-approach-to-data)) |
| Metric definitions | Import dbt Semantic Layer / MetricFlow metrics, or a generic YAML metric spec | Cube, LookML, Atlan glossary | The semantic layer is where certified definitions already live ([dbt](https://docs.getdbt.com/docs/build/semantic-models)) |
| Identity | SAML/OIDC SSO, SCIM provisioning | Group-to-role mapping | A shared token is not an identity model |
| Where people work | Slack/Teams app, or an embeddable API for the BI tool | Browser extension | The pain happens in the Slack thread, not in a new console |
| Evidence egress | Receipt export to S3/GCS, webhook, or SIEM | GRC connector (Vanta, Drata, AuditBoard) | Audit evidence has to live where the auditors live |
| Already present | REST API, Python SDK, MCP server | - | [README](../../README.md) |

### 3.2 Trust

The question is not "what is your benchmark score?" - everyone has one. It is "what happens on *my* data, and how would I know?".

What I would want to see:

- **A shadow-mode evaluation on the customer's own warehouse**, not a public benchmark: 100-500 real questions with known answers, run silently for four to six weeks, compared against certified BI numbers.
- **False-accept rate as the headline metric.** Of answers Crosscheck marks `ACCEPTED`, how many were actually wrong? A verifier that accepts everything looks perfect on pass rate and is worthless. This is the number that matters, and almost no vendor reports it.
- **Coverage and refusal rate.** If it refuses 60% of what the team asks, it is a demo, not a tool. If it refuses 2%, the acceptance rule is probably too loose.
- **Calibration and failure taxonomy.** When it says `DISPUTED`, how often is it right? What classes of error can it not catch?
- **Published limitations and an independent evaluation.** The repo's FAQ #11 is a good model: state the limitation before the customer finds it.
- **Model version pinning and a bring-your-own-model path.** The model is a boundary in Crosscheck's architecture; the buyer will want to point it at their approved endpoint.

### 3.3 Deployment

- **Self-hosted or VPC deployment.** Docker Compose already exists; a Helm chart and a managed option would complete the picture.
- **Data handling:** no training on customer data, configurable retention, deletion on request, encryption in transit and at rest, customer-managed keys.
- **Security attestations:** SOC 2 Type II and ISO 27001 are the floor for a fintech buyer, plus a recent pen-test summary, a DPA, a subprocessor list, and an incident-response process.
- **Secrets and egress:** no API keys in env files; explicit egress allowlist (model endpoint only); air-gapped/offline mode is a genuine differentiator for banks, and the offline policy already makes it possible.
- **Operability:** OpenTelemetry traces, audit-log export, health/metrics endpoints (already present), an SLO, and a documented backup/restore story (already present).

### 3.4 Definitions

- **A governed metric catalog** with one owner per metric, a version, and a description in business language.
- **The definition shown with the answer**, not just the number: "net revenue = gross item revenue - refunds, excluding cancelled orders, v3".
- **Definition diff and re-verification.** When the definition changes, old receipts should be re-evaluable against the new one, and the difference should be visible.
- **Freshness SLA per input table.** A correct query over stale data is still a wrong answer.
- **A conflict path.** If the agent's definition and the catalog's disagree, that should be a `DISPUTED` state, not a silent choice.

### 3.5 Access control

- **User identity propagated to the warehouse**, so the agent is never more privileged than the person asking. The query should run as them, or with their entitlements.
- **RBAC plus row/column-level policies**, enforced in the warehouse rather than re-implemented in the agent.
- **PII masking in stored artifacts.** The receipt is a copy of the data; it needs the same classification and retention rules as the source.
- **Per-dataset ACLs and an approval flow** for sensitive tables.
- **An access audit log:** who asked what, who saw which artifact, who exported which receipt.
- **Tenant isolation** if more than one team or business unit will use it.

### 3.6 The pilot gate

A one-page checklist I would expect a data lead to hand to a vendor:

| Gate | Minimum to pass |
| --- | --- |
| Data access | Read-only warehouse connector, customer-managed credentials |
| Identity | SSO + RBAC + per-user entitlement pass-through |
| Data handling | No training on customer data; retention and deletion controls; encryption; DPA |
| Attestations | SOC 2 Type II, ISO 27001, pen-test summary |
| Evidence | Signed, exportable receipts with a retention policy |
| Definitions | Import from the semantic layer; definition version in every receipt |
| Accuracy | Shadow-mode report with false-accept rate, coverage, and calibration on the customer's data |
| Operations | Observability, SLO, incident response, backup/restore |
| Exit | Full data export and deletion on termination |

---

## 4. Five product changes, ranked

Ranked by a simple rule: does it block a pilot entirely (1-2), does it convert a pilot into a purchase (3-4), does it expand the market after that (5).

### 1. Warehouse connector + semantic-layer bridge (read-only)

**What.** A read-only connector for Snowflake, BigQuery, Databricks, and Postgres, plus ingestion of dbt Semantic Layer / MetricFlow metric definitions. Show the definition and its version in the receipt.

**Why it is first.** Without it, Crosscheck cannot run on the data that matters. Everything else in this list is theoretical if the only inputs are CSV, SQLite, and DuckDB. It also partially closes the definition gap, because the certified definition comes from the customer's catalog rather than from a hard-coded metric pack.

**Effort.** High - dialect handling, credential management, query guards, and a semantic-model parser.

**Success measure.** A pilot team points it at one schema and asks 20 questions using their certified metrics, with the definition visible in every receipt.

### 2. Identity-aware access control

**What.** SSO (SAML/OIDC), SCIM, RBAC, per-user warehouse entitlement pass-through, per-dataset ACLs, PII masking in artifacts, and an access audit log.

**Why it is second.** Security review is a hard gate, and 52% of data leaders name data access as their top AI concern ([Atlan](https://atlan.com/know/state-of-enterprise-data-ai-2025)). A bank will not connect its warehouse to a shared bearer token. This is also what makes the artifact store safe: today the receipt contains the data.

**Effort.** Medium-high - mostly product and integration work, not protocol work.

**Success measure.** Passes a standard fintech security questionnaire without exceptions, and a query run by a restricted user never returns restricted rows.

### 3. Shadow-mode evaluation harness with a trust report

**What.** A repeatable harness that replays a customer's known questions against their warehouse, compares to certified answers, and produces a report: false-accept rate, coverage, calibration, error taxonomy, per-metric breakdown.

**Why it is third.** It converts "trust us" into evidence, and it gives the data lead the pilot success criteria they need for a risk committee. It is also the fastest way to find out where the protocol is actually weak, because it measures the verifier rather than the model. The 95% of enterprise AI pilots that fail are mostly failing on demonstrated value, not capability ([MIT NANDA via Fortune](https://fortune.com/2025/08/18/mit-report-95-percent-generative-ai-pilots-at-companies-failing-cfo)).

**Effort.** Medium.

**Success measure.** A one-page report a data lead can take to their risk committee, with a number they can argue about.

### 4. Audit-grade receipt

**What.** Sign receipts; anchor hashes in an external timestamp or transparency log; add retention/WORM export; record human approval events with identity; include the definition version and dataset snapshot; publish a mapping from receipt fields to EU AI Act Article 12/15 evidence and SOX ITGC evidence.

**Why it is fourth.** For a regulated buyer this is the differentiator against a generic BI agent, and Crosscheck is closer to it than most tools. But it only matters after 1-3 exist, because there is no point timestamping a receipt for a number the customer could not have generated.

**Effort.** Medium.

**Success measure.** An external auditor accepts a receipt as evidence for one AI-assisted control, or says precisely what is missing.

### 5. Verifiable coverage expansion

**What.** Extend from four metrics to the question shapes people actually ask: trends, period-over-period, rankings, rates, arbitrary dimensions, and multi-part questions. Keep the same acceptance rule.

**Why it is fifth.** Current refusals are principled, and refusal is a trust feature, but a tool that cannot answer "which segment grew fastest" is a demo. Expanding coverage is risky without 1-4 in place, because more surface area means more chances to be confidently wrong.

**Effort.** High - each new shape needs a genuinely different verifier method, not just a new prompt.

**Success measure.** Over 80% of a pilot team's top 50 questions are answerable with no increase in false-accept rate.

---

## 5. What not to change

- **Never publish on disagreement.** The `ESCALATED` terminal state with no answer is the product's most credible behaviour. Keep it.
- **Keep the refusal path.** "I can't verify that" is a feature. Removing it to improve demo coverage would put Crosscheck in the same category as the tools it is differentiated from.
- **Keep the model as a boundary.** The protocol, tools, and evidence should stay identical whether the agents are a frontier model or the offline policy. That is what makes the trust story credible.
- **Don't chase benchmark accuracy.** The benchmark-to-production gap is the reason this product exists. A higher Spider score is not the goal; a lower false-accept rate on a real warehouse is.

---

## Sources

**Surveys and industry reports**

- dbt Labs, *2026 State of Analytics Engineering Report* (363 respondents, Dec 2025-Feb 2026): <https://www.getdbt.com/resources/state-of-analytics-engineering-2026>
- Atlan, *The State of Enterprise Data & AI* (561 data professionals): <https://atlan.com/know/state-of-enterprise-data-ai-2025>
- MIT NANDA, *The GenAI Divide: State of AI in Business 2025*, as reported by Fortune: <https://fortune.com/2025/08/18/mit-report-95-percent-generative-ai-pilots-at-companies-failing-cfo> (original report: <https://mlq.ai/media/quarterly_decks/v0.1_State_of_AI_in_Business_2025_Report.pdf>)

**Benchmarks and error studies**

- Fangyu Lei et al., *Spider 2.0: Evaluating Language Models on Real-World Enterprise Text-to-SQL Workflows*, ICLR 2025: <https://arxiv.org/abs/2411.07763>
- Jiawei Shen et al., *A Study of In-Context-Learning-Based Text-to-SQL Errors*: <https://arxiv.org/abs/2501.09310>
- Recce, *Benchmarks Lie: What a Turing Award Winner Found When He Tested Text-to-SQL on Real Data* (interview with Michael Stonebraker): <https://blog.reccehq.com/benchmarks-lie-what-a-turing-award-winner-found-when-he-tested-text-to-sql-on-real-data>
- BIRD text-to-SQL benchmark: <https://bird-bench.github.io>

**Fintech engineering**

- Monzo, *A "meshy" approach to Data: Enabling 100+ teams to build Data Models*: <https://monzo.com/blog/a-meshy-approach-to-data>
- Stripe, *Ledger: Stripe's system for tracking and validating money movement*: <https://stripe.dev/blog/ledger-stripe-system-for-tracking-and-validating-money-movement>
- Plaid, *Data quality drives better fintech experiences*: <https://plaid.com/blog/data-quality-drives-better-fintech-experiences>

**Definitions and semantic layers**

- dbt, *Semantic models* (MetricFlow): <https://docs.getdbt.com/docs/build/semantic-models>

**Regulation, audit, and model risk**

- EU AI Act, Article 12 (record-keeping): <https://artificialintelligenceact.eu/article/12/>
- EU AI Act, Article 15 (accuracy, robustness, cybersecurity): <https://artificialintelligenceact.eu/article/15/>
- EU AI Act, Article 113 (application dates): <https://artificialintelligenceact.eu/article/113/>
- SEC, *FY 2026 Examination Priorities*: <https://www.sec.gov/files/2026-exam-priorities.pdf> (summary: <https://corpgov.law.harvard.edu/2026/01/04/2026-sec-division-of-examinations-priorities>)
- PCAOB, AS 2201: <https://pcaobus.org/oversight/standards/auditing-standards/details/AS2201>
- PCAOB, *AI and the Pursuit of Audit Quality: A Regulatory Perspective*: <https://pcaobus.org/news-events/speeches/speech-detail/ai-and-the-pursuit-of-audit-quality--a-regulatory-perspective>
- Federal Reserve, SR 11-7, *Guidance on Model Risk Management*: <https://federalreserve.gov/bankinforeg/srletters/sr1107.pdf>
- Federal Reserve, SR 26-2, *Revised Guidance on Model Risk Management* (April 2026): <https://federalreserve.gov/supervisionreg/srletters/sr2602.pdf>

**Crosscheck internal references**

- [README](../../README.md), [FAQ](../FAQ.md), [Architecture](../ARCHITECTURE.md), [Product spec](../PRODUCT_SPEC.md)
- [AI Act record-keeping research](ai-act-record-keeping.md)
