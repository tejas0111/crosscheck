# Business case (one page)

Nothing here is validated: there are no users and no revenue. This states the
hypothesis so it can be attacked, not as evidence.

## One ideal customer

**A regulated, mid-market fintech analytics team** (roughly 50-500 people) that
already ships AI-assisted SQL or dashboards and must defend individual numbers to an
auditor, a board or a regulator. They own a warehouse, a handful of metrics that
matter (revenue, MRR, orders), and the awkward job of explaining why two systems
disagree.

## The job to be done

"Before this number leaves the building, prove it is right - or show me why it is not."
Today that is a spreadsheet, a screenshot and a senior analyst's memory.

## The wedge

A **per-answer receipt**: the two methods, the artifact hashes, the dataset identity,
and, for disputes, the ruling and rejected attempt. Anyone with the matching data
and metric definition can re-run it. It is useful on its own
(one disputed number), and it is the shape an audit trail needs.

## Who pays

An analytics or finance team - the data/analytics lead owns the budget - preparing a
board-level or audited report that must defend a number. The analyst is the daily user.
The commercial unit is a **verified answer**, priced like the consumption meters the
market already accepts (ThoughtSpot credits, Snowflake credits), with the open-source
core free.

## How it is sold

1. **Open-source core** (Apache-2.0) - judged, embedded, extended with
   `MetricDefinition`.
2. **Hosted verification** for teams that want receipts retained, signed and searchable
   without running the service themselves.
3. **Integrations first**: MCP server and Python SDK, so it can sit behind the
   analytics agent a team already uses.

## Pricing hypothesis (untested)

- Free for the open-source core.
- Hosted: per verified answer, with a floor per team; signing and retention included.
- Later: per seat for the console and the audit export.

The unit economics hinge on cost per verified answer - dominated by model calls when a
model is configured. The offline policy is cheap; a model-backed run is not, which is
why the budget breaker and the per-run accounting already exist.

## Adoption path

Pilot on **one reconciliation workflow** (e.g. monthly MRR sign-off) with a single
metric pack. Success means: the team chooses the receipt over its spreadsheet for one
reporting cycle, and at least one dispute it would have missed is caught.

## Evidence we have, and do not

- **Have:** a working protocol, 953 tests collected, a temporary review deployment
  and a live free-model demo (`docs/ONLINE_DEMO.md`), zero false accepts on 400
  plan-built runs, MCP and Python SDK integrations, DuckDB by default and an optional
  live PostgreSQL connector.
- **Do not have:** a customer, a pilot, a price anyone paid, a durable paid SLA or
  uptime history, or evidence from a customer's production warehouse.

## Why now

AI analytics adoption is rising while tolerance for unverifiable numbers is falling
(audit and AI-governance pressure). The two trends make "show me the receipt" a
plausible buying criterion - if the receipt can be produced cheaply.
