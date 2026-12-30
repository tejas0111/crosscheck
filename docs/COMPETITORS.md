# Competitive landscape: Crosscheck

**Research date:** 2026-12-30 (UTC)

**Subject:** Crosscheck, the verification layer for AI data answers: SQL plus an
independent recompute, artifact-grounded adjudication, targeted retry, and a
receipt that can be verified by re-executing both accepted and rejected
steps against a pinned snapshot; hosted/keyed receipts are Ed25519-signed
([README](../README.md), [FAQ](FAQ.md), [Judge pack](JUDGE_PACK.md)).

**Bottom line:** "Check SQL before it runs" and "monitor agents in production"
are crowded categories. Crosscheck's defensible wedge is narrower: a
**gated, different-method acceptance protocol with portable, re-executable
evidence** (Ed25519-signed for hosted/keyed receipts), including evidence of
the rejected attempt. The
closest reviewed comparator is Gulliver's `verify-answer`; it is stronger on
connector and agent-harness breadth, while Crosscheck's receipt and retry
protocol is stronger on portable audit evidence.

## Method and caveats

- Reviewed public product pages, documentation, and open-source READMEs on
  2026-12-30. No accounts were created, no sales calls were held, and no
  competitor product was run hands-on. Performance, coverage, security, and
  customer claims are vendor/project claims, not independently reproduced
  tests, unless explicitly described as a local check.
- This is a category comparison, not a feature-by-feature procurement matrix.
  Several comparators solve adjacent problems (data quality, production
  observability, or general model verification) rather than the same job.
- **Access limitations:** the official Zyrelyx Devpost event and project-gallery
  pages returned HTTP 403 (Cloudflare challenge) to automated fetches; the
  gallery is also indexed by search as not yet published, and Devpost's indexed
  data marks `winners_announced: false` with winners due 2027-01-09. No official
  entries or winners were therefore available to review. AYA
  Second-Opinion, a potentially adjacent product, timed out from this network;
  its claims are not scored below. Details are in [Access log](#access-log).
- URLs were checked with HTTP requests on the research date. Product pages and
  documentation change; recheck before repeating any specific claim.

## Comparison table

| Alternative + live URL | What it actually does (with evidence) | Strength | Gap relative to Crosscheck | Our fair advantage / test |
| --- | --- | --- | --- | --- |
| **Vuon Query checks** — <https://vuon.ai/product/sql-correctness> · [docs](https://docs.vuon.ai/query-checks) | Checks agent-written SQL **before it reaches the warehouse**. The product page says a linter knows SQL and "Vuon also knows your data"; its docs say it parses the SQL, resolves catalog objects, and checks declared joins, metric binding, row validity, time bounds, aggregation, read-only access, and performance. It offers Observe / Standard / Strict modes and can refuse a query or require a justification; an agent reason is recorded but "doesn't verify it". | Pre-execution prevention, semantic-layer enforcement, warehouse breadth (BigQuery, Snowflake, Databricks, Redshift), MCP integration, enterprise controls (the page displays SOC 2 Type II, HIPAA, GDPR badges). | It validates the SQL against declared semantics; it does **not** independently recompute the numeric answer, adjudicate a disagreement over artifacts, or issue a signed answer receipt that replays accepted and rejected attempts. Its assurance depends on the semantic layer being right and complete. | On a supported net-revenue question with the demo refund fan-out, test both on the bad query; then ask both for portable evidence of the final accepted number. Vuon should show a rule finding and query record; Crosscheck should show the disputed value, ruling, retry, and an offline-verifiable receipt. Do not claim Crosscheck replaces semantic-layer prevention; it is a second gate. |
| **Gulliver `verify-answer`** — <https://github.com/laaielichter/Gulliver> · [docs](https://github.com/laaielichter/Gulliver/blob/main/docs/features/verify-answer.md) | An MIT-licensed MCP server/CLI for SQL agents. `gulliver_verify_answer` runs read-only, budget-gated checks on **real data** for rules GA001–GA008, including join fan-out, chasm/row-count multiplication, dropped rows, `LEFT JOIN` turned inner, `NOT IN` with NULL, grain violations, and `join-not-verifiable` warnings; optional total reconciliation uses `--expect` or an `--against` second query. It returns `status: fail` when the number should not be presented; it also has cost preflight, linting, rehearsal, and local hash-chained receipts. | Directly attacks the same silent-failure class, needs no pre-built semantic model, gives measured evidence and fixes, offers many agent integrations, and publishes reproducible benchmark code and stated limitations. For `verify-answer`, its docs claim end-to-end testing on DuckDB and parse-level validation on Postgres, BigQuery, and Snowflake, not live execution on those three. Its operations/budget features are substantially broader than Crosscheck's. | Its own docs state it "checks the SQL against the data, not against the question." The second formulation is optional, not a mandatory different-method gate; there is no documented analyst→verifier→adjudicator→retry protocol. Receipts are local files whose hash chain is rebuildable if unkeyed; the docs do not claim public-key signatures or offline replay of a rejected attempt and adjudication. | Strongest head-to-head. Use the same bad revenue query and the same supported metric; if both catch it, compare the **evidence**, not just detection: can a third party with the receipt and pinned dataset snapshot (the verification bundle) re-execute both accepted and rejected steps and detect a tampered answer? Gulliver gives measurements and local chain integrity; Crosscheck claims a signed, pinned receipt with both methods and the ruling. Record misses on both sides. |
| **VeriSQL** — <https://github.com/Sneha21032004/veriSQL> | Open-source (MIT) deterministic SQL verification and repair gateway. The README lists 12 checks across AST, schema, plan, execution, and invariants (for example cartesian joins, `NOT IN (NULL)`, timestamp equality, date coverage, PII access), optional auto-repair, dbt/CI integration, connectors for DuckDB/Postgres/Snowflake/BigQuery, and a hash-chained audit JSONL. It reports a benchmark of 83.3% recall / 90.9% precision and uses an optional LLM critic in a confidence band. | Pre-execution checks, zero-token repair, multiple dialects/connectors, CI/dbt use, and a tamper-evident audit trail. A useful complementary "shift-left" layer. | Its primary guarantee is that a query passes deterministic structural/rule checks; it does not compute an independent answer value and bind that value to a signed, re-executable receipt. The audit chain is not a public-key signature and the benchmark is project-reported. It is also early-stage (the live repo showed 3 stars and 12 commits on 2026-12-30). | On a legal query that double-counts through a one-to-many join, compare detection and then ask each to prove the accepted number by a different method. VeriSQL can provide rule findings and a hash-chained log; Crosscheck can provide two computed artifacts, a ruling, and a receipt that re-runs both. Explicitly test rule gaps and false positives rather than accepting headline precision/recall. |
| **Monte Carlo Agent Trust** — <https://docs.getmontecarlo.com/docs/agent-observability> | Observability and diagnosis for production AI agents. Docs describe ingesting OpenTelemetry traces, monitoring context, performance, behavior, and output, detecting failures, and having "Bayes" diagnose causes and propose verified fixes for human approval. It also traces failures back to source data and lineage. | Production-scale monitoring, automatic root-cause analysis, cross-agent/data view, and an improvement loop. Much stronger operationally than a per-answer protocol. | It is monitor-diagnose-fix rather than a deterministic pre-publication gate. The docs describe traces, monitors, evaluations, and fix proposals, not an independent numeric recomputation required for publication or a signed, offline-re-executable answer receipt. | Same wrong-number incident: Monte Carlo should help find and explain it across traces; ask for a portable proof that **this specific published answer** was independently derived from pinned data. Crosscheck's public claim is that no answer is published on unresolved disagreement and that the receipt is re-runnable. Test with a pinned synthetic incident, not a production account. |
| **Great Expectations (GX Core)** — <https://github.com/fivetran/great_expectations> | Open-source (Apache-2.0) data quality framework. Its README describes Expectations as "expressive and extensible unit tests for your data," with automatically generated validation documentation and broad integrations. | Mature data-quality ecosystem, dataset- and column-level Expectations, CI fit, and strong community adoption. Excellent for preventing bad data from entering pipelines. | Validates datasets and table-level expectations, not whether an AI's specific SQL answer matches an independent derivation. Clean data can still produce a wrong answer through a bad join; GX does not provide answer-level adjudication or signed re-executable receipts. | On clean seed data plus a fan-out query, normal table-level Expectations can pass while the answer is wrong. Test Crosscheck on the same supported metric and show the disputed value and receipt. Do not compare against a hand-written custom expectation for the exact question without counting its authoring cost. |
| **LLM-as-a-Verifier** — <https://github.com/llm-as-a-verifier/llm-as-a-verifier> · [docs](https://www.llm-as-a-verifier.com/docs/) | General-purpose verification framework that extracts fine-grained rewards from scoring-token logprobs, repeats evaluations, and decomposes criteria. It uses a Probabilistic Pivot Tournament for best-of-N selection; progress tracking uses the fine-grained reward via `track`/`ProgressTracker`. The README and docs report benchmark results across coding, robotics, and medical agent tasks; it is MIT-licensed. | Model-agnostic, no task-specific parser or execution environment, strong empirical benchmarks, and useful for ranking candidate trajectories and dense RL rewards. | It is a probabilistic LLM judge/scorer over outputs or trajectories. It does not execute the data query, independently recompute the number from source rows, pin a dataset snapshot, or issue a signed, re-executable answer receipt. | Present a right and a plausibly wrong SQL-backed answer to both. The LLM verifier returns scores/rankings; Crosscheck's supported path computes both values and compares artifacts, then can replay the receipt offline. This is a fair test only inside Crosscheck's supported metric grammar; outside it, Crosscheck should refuse rather than pretend to verify. |

### Screened but not verified: AYA Second-Opinion

Search results index <https://aya.network/products/aya-second-opinion> with a
snippet describing a second opinion that sits beside a pipeline and re-derives
a data answer independently. That would be directly adjacent to Crosscheck if
accurate. However, the page and the AYA site timed out from this sandbox on
2026-12-30, so the snippet could not be independently reproduced or verified;
no claim or feature above is treated as verified here. **Recheck this rival
before any submission claim of uniqueness.**

## Strongest rival and one verifiable advantage

**Strongest reviewed rival: Gulliver `verify-answer`.** It overlaps the most on
the actual job — taking an agent's SQL answer, measuring real-data traps such
as fan-out, and refusing a number when checks fail. It is also more mature in
breadth: many agent integrations, cost/rehearsal guardrails, several engines,
and published benchmark material. Vuon is stronger on pre-execution and
semantic-layer enforcement, and Monte Carlo is stronger on production
observability; neither is as close to a per-answer verification artifact with
receipts.

**One verifiable Crosscheck advantage:** Crosscheck's receipt is designed to
prove the *correction*, not merely that a query ran. The documented flow records
the analyst's claim and SQL artifact, the verifier's different-method artifact
(for example SQL vs a row-level Python recompute), any rejected attempt, the
adjudicator's ruling, and the accepted answer. Verification re-executes every
step against the pinned dataset and checks bindings; it checks the Ed25519
signature when present or required (hosted/keyed receipts). The repository's
own command is documented as
`crosscheck verify receipt.json --dataset data` ([README](../README.md),
[Judge pack](JUDGE_PACK.md)). By contrast, Gulliver's receipt docs describe
local `.gulliver/` files with a hash chain, warn that anyone who can write the
folder can rebuild an unkeyed chain, and do not claim public-key signatures or
replay of rejected attempts ([Gulliver receipts docs](https://github.com/laaielichter/Gulliver/blob/main/docs/features/receipts.md)).
That is a narrower, testable difference in evidence portability, not a claim
that Gulliver cannot detect fan-out.

**Fair comparison card:**

1. Use the same small dataset and supported metric (for example Q3 net revenue)
   with one fan-out query and one correct query.
2. Run Gulliver `verify-answer` with grain/total checks and Crosscheck with its
   independent method.
3. Compare (a) whether each flags the bad query, (b) what evidence is emitted,
   (c) whether a third party can verify that evidence offline with the receipt
   and pinned dataset snapshot/bundle after the sender and service are gone,
   and (d) whether an edited answer or receipt is caught.
4. Report both misses and catches. Gulliver's docs explicitly limit their scope
   to SQL-vs-data, not question intent; do not penalize it for not being a
   different product.

## Three concrete improvements worth doing

1. **Add an advisory SQL preflight (and publish its miss rate).** Add an
   optional parser-backed preflight for a small, defensible subset of known
   traps — fan-out through a many-to-one join, `NOT IN` with a nullable
   subquery, and date-range boundary mistakes — exposed through the API/MCP as
   advisory findings **before** a run starts. It must never replace the
   independent-method acceptance rule. Ship it with a fixed adversarial corpus
   and a table of caught/missed/false-positive cases, including unsupported
   cases. This closes part of the prevention gap to Vuon, Gulliver, and VeriSQL
   without weakening Crosscheck's evidence claim. Feasible with an optional SQL
   parser dependency and tests on the shipped refund query.
2. **Add one live-tested external warehouse pilot, not a connector badge.**
   Choose either BigQuery or Snowflake and implement a read-only pilot that
   materializes a bounded, hash-pinned snapshot for the run, then executes both
   the SQL method and the independent recompute against that snapshot so
   offline receipt verification still works. Add live integration tests
   (skipped by default without credentials), explicit cost/row caps, and a
   clear "experimental, tested against one live account" statement. Until that
   passes, keep saying Snowflake/BigQuery are unsupported, as the repository
   already does in [Judge pack](JUDGE_PACK.md) and [Scale](SCALE.md). This
   addresses the clearest utility gap versus Gulliver and Vuon.
3. **Separate a durable production profile from the disposable sandbox.**
   Provide a supported deployment where run/event storage is not a single
   local SQLite file (for example PostgreSQL with a checked migration path),
   artifacts/snapshots live on durable storage, a worker lease or queue prevents
   duplicate transitions, and anonymous uploads/control-total writes are off by
   default. Test two API processes, a rolling restart, and post-restart receipt
   re-verification. Keep the temporary hosted review sandbox clearly labelled
   as a demo. This addresses the single-workspace/single-process and
   no-uptime limitations documented in [Deployment](DEPLOYMENT.md) and the
   [README](../README.md).

For a hackathon timeline, item 1 is the smallest high-credibility increment.
Items 2 and 3 are real product work; do not claim them until live tests and
failure-mode tests exist.

## Where Crosscheck is weaker today

- **Synthetic data and no production evidence.** The demo warehouse, SaaS
  history, tickets, and control-total fixture are generated and labelled
  synthetic. The FAQ explicitly says there are no users, revenue, or
  testimonials claimed, and the business case is unvalidated ([FAQ](FAQ.md)).
  Crosscheck has no production accuracy or incident-reduction data.
- **No Snowflake or BigQuery connectivity.** The operational data path is
  DuckDB/SQLite/PostgreSQL plus uploaded CSV/Parquet/SQLite/DuckDB datasets;
  [Scale](SCALE.md) explicitly lists cloud-warehouse connectors as future work.
  The metric grammar is bounded to built-in metrics plus declared contracts,
  and deeper schemas require engineering ([Metric contracts](METRIC_CONTRACTS.md),
  [README](../README.md) limitations).
- **Single-process, single-workspace hosting.** Deployment is described as one
  web process plus a SQLite file; the event store remains SQLite even when
  PostgreSQL is used as the query backend. Storage and run state are one shared
  workspace rather than multi-tenant isolation, and the hosted review instance
  is a disposable, no-uptime sandbox ([Deployment](DEPLOYMENT.md),
  [README](../README.md)).
- **Same-author assurance by default.** SQL and the row-level recompute are
  structurally different methods but authored by the same project; they can
  share a wrong business definition. Without an operator-supplied oracle or
  control total, the default assurance is `same-snapshot`, proving internal
  consistency and re-execution rather than external truth ([README](../README.md),
  [FAQ](FAQ.md)).
- **A narrower feature surface than the platforms.** It has no pre-execution
  semantic layer, query-cost governance, agent trace monitoring, automatic
  repair, or broad connector catalog. It deliberately refuses questions outside
  its verifiable grammar, which is honest but limits demo coverage.
- **Receipt-signing caveat.** Hosted receipts are Ed25519-signed. Local
  offline-policy receipts are checksum-sealed and unsigned; they prove data and
  methods only unless verified with `--db` (which checks event-chain provenance)
  or signed with a signing key. "Signed receipt" should therefore always be
  qualified by deployment mode ([README](../README.md)).
- **No independent head-to-head benchmark.** This review is public-docs only.
  The repository's own tests and benchmarks do not establish superiority over
  these projects, and several competitors publish their own evaluation suites.

## Access log

Checked from the research sandbox on 2026-12-30 UTC with ordinary HTTP GETs
(following redirects, 20-second timeout). "200" means the page was reachable,
not that every claim on it was independently validated.

| Resource | Result |
| --- | --- |
| [Zyrelyx Global AI Hackathon](https://zyrelyx-global-ai-hackathon.devpost.com/) | **403** Cloudflare challenge. Search-index excerpt shows event details and a winners announcement scheduled for 2027-01-09. |
| [Zyrelyx project gallery](https://zyrelyx-global-ai-hackathon.devpost.com/project-gallery) | **403** Cloudflare challenge. Search-index excerpt for the same official URL says: "The hackathon managers haven't published this gallery yet, but hang tight!" No official entries or past winners could be inspected. |
| [AYA Second-Opinion](https://aya.network/products/aya-second-opinion) | **Timed out** (`000` from curl). Excluded from verified comparisons; see note above. |
| [Vuon query checks](https://vuon.ai/product/sql-correctness), [Vuon docs](https://docs.vuon.ai/query-checks) | **200**; docs read directly. |
| [Gulliver](https://github.com/laaielichter/Gulliver), [verify-answer docs](https://github.com/laaielichter/Gulliver/blob/main/docs/features/verify-answer.md) | **200**; repository and docs read directly. |
| [VeriSQL](https://github.com/Sneha21032004/veriSQL) | **200**; README read directly. |
| [Monte Carlo Agent Trust docs](https://docs.getmontecarlo.com/docs/agent-observability) | **200**; docs read directly. The marketing page returned a bot-verification loader, so the docs page is the cited source. |
| [Great Expectations](https://github.com/fivetran/great_expectations) | **200**; README read directly. |
| [LLM-as-a-Verifier](https://github.com/llm-as-a-verifier/llm-as-a-verifier), [docs](https://www.llm-as-a-verifier.com/docs/) | **200**; README and docs read directly. |
