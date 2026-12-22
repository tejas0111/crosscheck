# 0005 - Metric packs: a dataset is routed, not assumed

- **Status:** accepted
- **Date:** 2026-12-22

## Context

The first version assumed one shape: orders, order_items and refunds, with revenue at
the centre. That is a demo, not a product. A user who uploads a subscription business's
CSVs should get the methods that fit *their* data, and the verifier must not quietly
compute a revenue metric that does not exist in it. Hard-coding one schema also means
every new domain edits the orchestrator.

## Decision

Declare each supported domain as a `MetricPack`: the tables it requires, the metrics it
can verify, and a default metric. `pack_for(tables)` picks the pack from the dataset's
table names; the planner passes the pack's metric list into intent parsing, so a question
is only ever mapped to a metric the data can answer.

Two packs ship: the warehouse (orders/order_items/refunds -> revenue, order count, AOV)
and SaaS (accounts/subscriptions -> MRR). Adding a pack means adding its tables, its
recompute function and its query templates - not touching the protocol.

## Consequences

- The same protocol, receipt and guards run on different domains; only the two methods
  behind the artifacts change.
- An unsupported dataset fails with a message that names the expected tables, instead of
  a `KeyError` deep inside a query.
- The metric is part of the receipt's recompute inputs, so a receipt re-verifies the
  exact metric that produced it.
- A pack must supply *two genuinely different* methods; that is the real cost of adding
  one, and the reason the registry is small.

## Alternatives considered

- **One universal schema with a mapping layer** - rejected: it hides the domain and makes
  the independent method meaningless (both sides would read the same mapped table).
- **Plugin entry points** - deferred: a small explicit tuple is easier to audit than
  dynamic discovery, and there is no third-party pack yet.
