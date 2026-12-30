# Metric definitions and receipt guarantees

**“Verified” means the calculation checked out for the recorded definition, filters,
snapshot and tolerance.** It does not establish which definition finance intended,
whether the source is complete, or whether booked orders qualify as recognized revenue.

For example, both of these questions have valid, different answers on the synthetic demo:

| Question | Order status filter | Answer |
| --- | --- | ---: |
| What was net revenue in Q3 for enterprise customers? | None | $97,653.58 |
| What was net revenue in Q3 for completed enterprise customers? | `status=completed` | $89,558.33 |

Both use `revenue:booked-all-statuses-v1`. **Read the filters alongside the definition.**
Approving this identifier alone does not enforce completed-only reporting.

## Built-in metrics

The [metric registry](../src/crosscheck/metrics.py) selects the first pack whose required
tables are present. The warehouse pack precedes SaaS. The identifiers below are the
`definition` values written to new receipts.

### Warehouse: orders with items

1. Filter `orders` by any specified `segment`, `region`, `status` and `created_at` bounds.
   All conditions must hold on the **same order**. With no status filter, every status
   qualifies, including `completed`, `cancelled` and `refunded`. Cancellation does not
   zero out the items. A status label alone never creates a refund.
2. Keep each matching `order_id` with at least one `order_items` row, even if its gross
   is zero. Let **N** be the number of these distinct orders and **G** the sum of
   `qty × unit_price` across their items.
3. Let **R** be the sum of `refunds.amount` for those orders. Count each refund row once,
   regardless of refund status or date. No refund means zero deduction. Ignore children
   of unknown orders; the Python evidence counts refund rows on selected orders without
   items as `refunds_without_items` and excludes them from R.

| Receipt definition | Calculation | Unit and interpretation |
| --- | --- | --- |
| `revenue:booked-all-statuses-v1` | G − R | USD booked net; over-refunds can make it negative. |
| `order_count:booked-orders-v1` | N | Orders, not customers, items or joined rows. |
| `aov:booked-net-per-order-v1` | (G − R) / N | USD per order. Fully refunded orders still count in N. |
| `refund_rate:refunded-over-gross-orders-v1` | 100 × R / G | Percent of gross **dollars** refunded, not the fraction of orders refunded. Zero if G = 0; no cap at 100%. |

The [rigorous SQL](../src/crosscheck/agents/analyst.py) aggregates items and refunds
separately before combining dollar amounts, and counts distinct order IDs for counts.
The [Python recomputation](../src/crosscheck/tools/recompute.py) groups rows by ID.
See the [constructed examples and edge cases](../tests/test_metric_contract.py) and
[refund rate tests](../tests/test_refund_rate.py).

### SaaS: latest subscription per account

`mrr:latest-subscription-row-v1` is monthly recurring revenue in USD. Filter `accounts`
by segment and/or region. For each matching `account_id`, take **one** `subscriptions`
row: greatest `effective_at`, then greatest `subscription_id` as text. Sum the selected
`mrr` values. A tie goes to `"9"` over `"10"`, even if that row has lower MRR. Accounts
without a subscription and subscriptions without a matching account contribute nothing.

“Latest” means latest in the snapshot. There is no wall-clock cutoff, active-status
test or sum of historical rows. The [planner](../src/crosscheck/agents/planner.py)
refuses periods and order statuses for MRR. The text tie-break is pinned by
[the numeric-ID test](../tests/test_metric_contract.py). For tied dates, use text IDs:
the [in-database recompute helper](../src/crosscheck/duckdb_recompute.py) orders the
native ID column without the rigorous SQL's text cast, so numeric ordering can differ.

### Dates, rounding and empty results

- **Dates:** Warehouse bounds apply to `orders.created_at`, never to refund events.
  ISO calendar dates use `start ≤ created_at ≤ end`. A lone ISO date selects that day.
  `from`/`since` and `until`/`to` include the named day; `before` and `after` exclude it
  by shifting the bound one day. Q3 2026 is July 1 through September 30. A bare quarter
  needs a single dataset year. Relative periods use the dataset's latest reference date,
  not today's date. No period means the whole snapshot.
- **Rounding:** The Python path uses floating-point arithmetic and `round(value, 2)`
  on final USD and percentage values. It divides unrounded totals for AOV and refund
  rate. Counts are integral. Python breaks exact ties toward even, but decimal inputs
  may not be exact binary ties. For example, `round(-110.505, 2)` gives `-110.50`
  when displayed as money. The rigorous queries use SQL `ROUND(..., 2)`; this is **not
  a cross-engine decimal half-even guarantee**.
- **Agreement:** The default absolute tolerance is `0.01` in the metric's units
  (one cent or 0.01 percentage point), with zero relative allowance. The
  [comparison rule](../src/crosscheck/tolerance.py) accepts a difference up to the
  larger of the absolute tolerance and the relative allowance on the larger magnitude,
  plus `1e-9` float slack. See [tolerance tests](../tests/test_tolerance.py).
- **Empty versus zero:** Python returns zero for an empty built-in aggregate, including
  AOV when N = 0. SQL can return `NULL` for empty sums or zero for counts and refund
  rate. The [orchestrator](../src/crosscheck/orchestrator.py) escalates a `NULL` or a
  zero within the absolute tolerance with no qualifying orders or subscription-bearing
  accounts: **no answer, no receipt**. A populated slice can verify at zero, as in
  [February 2026 enterprise refund rate](../tests/test_zero_values.py).

## Worked examples: what changed the number?

The [demo generator](../src/crosscheck/dataset.py) uses seed 54 and 620 orders in 2026.
These are the Q3 enterprise rows in [the bundled snapshot](../data/demo):

| Order status | Orders | Gross items | Refunds | Net revenue |
| --- | ---: | ---: | ---: | ---: |
| Completed | 47 | $91,693.00 | $2,134.67 | $89,558.33 |
| Cancelled | 3 | $3,135.00 | $0.00 | $3,135.00 |
| Refunded | 5 | $6,598.00 | $1,637.75 | $4,960.25 |
| **All** | **55** | **$101,426.00** | **$3,772.42** | **$97,653.58** |

The eight non-completed orders add **$8,095.25**. Even completed orders have refund
rows. All-status AOV is $97,653.58 / 55 = **$1,775.52**; the refund rate is
100 × 3,772.42 / 101,426 = **3.72%**. Removing the segment filter gives **$293,481.35**
across 169 Q3 orders. Asking for “net revenue for mid-market customers” without a
period gives **$413,120.13** across 247 orders for the full snapshot.

These calculation errors differ from changing a filter:

| Example | What went wrong | Correction |
| --- | --- | --- |
| [March enterprise revenue](JUDGE_PACK.md), `run_9be9faf8b3f3-p2` | An inner join to refund totals dropped orders without refunds, leaving $8,782.67. | Keep all nine orders with a left join: $28,479.00 − $495.33 = **$27,983.67**, restoring $19,201.00. |
| [Q3 enterprise AOV](MODEL_EVIDENCE.md), `run_f937de1c17e2` | SQL returned revenue, count and correct AOV. Crosscheck extracted the revenue column, claiming $97,653.58 **per order**. | Independent recomputation disputed the scalar. A single-column retry returned **$1,775.52**. |
| [Offline Q3 enterprise join](SCENARIOS.md) | Joining raw items to refunds repeated amounts and counted 150 joined rows. The resulting $115,722.63 / 150 gave $771.48. | Aggregate at order grain: **55 orders**, **$1,775.52** each on average. |

## Asking for a verifiable slice

The [intent parser](../src/crosscheck/intent.py) and planner support a bounded grammar.
These are examples of refusals, not a guarantee that every ambiguous paraphrase is
detected. Inspect the resolved filters before using the number.

| Unsupported request | What to ask or do instead |
| --- | --- |
| “Customers who had refunded orders” or “orders with a refund” | A customer cohort or refund-row existence test needs a different analysis. `status = refunded` tests only the order label. |
| `status != cancelled`, `status ≠ refunded`, numeric thresholds, or alternatives joined by `or` | Ask for one equality per dimension, or group by status. Supported built-in values include `completed`, `cancelled`, `refunded`; `enterprise`, `midmarket`, `smb`; `NA`, `EMEA`, `APAC`. |
| “Average customer revenue”, “average net revenue”, “net revenue per customer” | Ask for net revenue or average order value. A customer denominator needs its own definition. |
| A quarter list for one total, “from Q2 2026 to date”, “as of”, invalid or reversed dates | Name one period or an explicit range such as `from 2026-04-01 until 2026-12-31`. Use a comparison for two separate periods. |
| Revenue for everyone and AOV for enterprise in one request | Ask separately for different scopes. For a shared scope: “Net revenue and average order value for enterprise customers in Q3.” |

See [end-to-end refusal and acceptance examples](../tests/test_e2e.py) and
[date and intent tests](../tests/test_intent.py).

## Operator decisions before publication

**1. Have the metric owner sign off on the definition and scope.** Record the grain,
status policy, refund timing, date window, denominator and rounding requirements.
Use an explicit completed filter if that is the only difference. To enforce an approved
list during receipt verification, set `CROSSCHECK_APPROVED_DEFINITIONS` to comma-separated
identifiers. An unlisted or missing definition fails `definition.approved` when pinned.
This is a [verification policy](../src/crosscheck/definition_policy.py), not a filter
or an automatic sign-off at issuance. See [approval tests](../tests/test_definition_approval.py).

**2. Declare a different KPI under a new name.** Built-in names cannot be overwritten.
For a different business rule, supply a SQL template and independent row-walk specification
using the [contract guide](METRIC_CONTRACTS.md) and [example JSON](../config/metrics.example.json).
Use a distinct table shape when needed: a declared pack does not outrank a matching
built-in pack. Example from the repository root:

```sh
CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json \
  crosscheck run "How many open tickets in Q3 for enterprise customers?" --dataset data/tickets-demo
```

Alternatively, register the same JSON with `POST /api/metrics/contracts` and inspect
`GET /api/metrics/contracts`. Runtime registrations persist. Keep the contract with the
receipt: `declared:<name>-v1` identifies a name, not a hash of its logic. Use a new name
for a changed definition. See [loader](../src/crosscheck/metric_contracts.py),
[file tests](../tests/test_metric_contracts_config.py) and [API tests](../tests/test_metric_contracts_api.py).

**3. Decide what external evidence is required.** `assurance` describes the source;
`external_truth` records whether the receipt binds any external check.

| Evidence applied to this answer | `assurance` | `external_truth` | Sealed evidence |
| --- | --- | --- | --- |
| Two methods on the same snapshot only | `same-snapshot` | `false` | No oracle or control total |
| Matching operator control total only | `same-snapshot` | `true` | `reconciliation_expected` |
| Matching oracle, with or without a control total | `independent-source` | `true` | `oracle_sha256` and any applied control total |

- **Control total:** Set `CROSSCHECK_RECONCILIATION` to a JSON file or use
  `POST /api/reconciliation/totals`. [Matching](../src/crosscheck/reconciliation.py)
  requires the exact dataset SHA-256, metric and filter map. An unrelated entry gives
  no coverage. In the [synthetic example](../config/reconciliation.example.json), both
  methods get $93,097.63 for Q3 completed midmarket orders, but the $91,500.00 control
  blocks publication. See [reconciliation tests](../tests/test_reconciliation.py).
- **Oracle:** Supply a separately produced compatible extract via `CROSSCHECK_ORACLE_DATASET`,
  a database via `CROSSCHECK_ORACLE_PG_DSN`, or nominate an uploaded dataset with
  `POST /api/oracle` and `{"dataset":"ledger","required":true}`. Set
  `CROSSCHECK_REQUIRE_ORACLE=1` to require oracle binding; a control alone cannot satisfy
  it. The same metric and filters must agree on the other source within tolerance.
  A disagreement escalates without a receipt. See [oracle tests](../tests/test_oracle_source.py).

The [verifier](../src/crosscheck/receipts.py) checks `external_truth.consistent` against
sealed evidence and derives the flag for legacy receipts that omit it. See
[flag tests](../tests/test_external_truth.py), [settings](../src/crosscheck/config.py)
and [API routes](../src/crosscheck/api/app.py). An operator-entered total or a copy of
the demo is not an independent audit. Even a genuinely separate extract can share the
same mistaken business rule. Confirm the source and the owner's interpretation before
publishing the result.
