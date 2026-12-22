# Research - AI audit trails and Article 12 record-keeping

Cycle 6 pass (weakest area: the commercial "why now" for a product-heavy panel).

## Primary source

Regulation (EU) 2024/1689, **Article 12 - Record-keeping**, as published
(<https://artificialintelligenceact.eu/article/12/>, official text):

> "1. High-risk AI systems shall technically allow for the automatic recording of events
> (logs) over the lifetime of the system."

> "2. ... logging capabilities shall enable the recording of events relevant for: (a)
> identifying situations that may result in the high-risk AI system presenting a risk
> within the meaning of Article 79(1) or in a substantial modification ..."

> "3. For high-risk AI systems referred to in point 1 (a), of Annex III, the logging
> capabilities shall provide, at a minimum: (a) recording of the period of each use ...
> (b) the reference database against which input data has been checked by the system; (c)
> the input data for which the search has led to a match; (d) the identification of the
> natural persons involved in the verification of the results ..."

Applicability (Article 113): high-risk systems under Annex III from **2 December 2027**;
Annex I from 2 August 2028.

## Why this is relevant to Crosscheck

Article 12 describes exactly the shape Crosscheck already produces for an AI-generated
number:

| Article 12 asks for | Crosscheck has |
| --- | --- |
| automatic event logs over the system's life | append-only, hash-chained event log per run |
| identifying risky or modified behaviour | `verdict.rendered`, `claim.corrected`, `adjudication.ruled` |
| the reference database checked against | dataset sha256 recorded in every run and receipt |
| the input data behind a match | SQL text and result rows stored as content-addressed artifacts |
| humans involved in verification | the `ESCALATED` terminal state with no published answer |

## Honest boundary

Crosscheck is **not** a certified high-risk AI system and makes **no compliance claim**.
It is a reference implementation of the *record-keeping pattern* a regulated team would
need to build on: recorded methods, reproducible artifacts, dataset identity and a human
escalation path. The research is used to explain the commercial tailwind, not to assert
certification.

## How it is used

- The landing page adds a short quoted strip with the Article 12(1) sentence and the
  non-compliance caveat.
- The submission's "why now" mentions the audit-trail expectation for regulated teams.
- Nothing is claimed about certification, and no regulator is named as a customer.

## Sources

- Article 12 (official text): <https://artificialintelligenceact.eu/article/12/>
- Article 113 (application dates): <https://artificialintelligenceact.eu/article/113/>
- EU AI Act logging implementation guides (secondary, for context):
  <https://www.knowlee.ai/blog/ai-audit-trail-implementation-guide>
