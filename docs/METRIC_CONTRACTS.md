# Metric contracts

Crosscheck ships five built-in metrics (revenue, order count, AOV, refund rate, MRR) over two
table shapes. To use your own tables, declare a metric pair in JSON instead of
editing Python:

```bash
CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json \
  .venv/bin/crosscheck serve --port 8000
```

Or call `crosscheck.metric_contracts.load_contracts(path)` before starting an
`Orchestrator`. The same contracts load in the CLI, API, MCP server and SDK.

## Contract fields

| Field | Meaning |
| --- | --- |
| `name` | Identifier used in events and receipts; must not shadow a built-in. |
| `label`, `unit` | Display name and unit in answers. |
| `requires` | Tables the declared pack needs (can be a brand-new schema). |
| `filter_table` | Table carrying `segment`, `created_at`, `status`, `region` for `{filters}`. |
| `first_pass_sql` | Analyst's SQL template; `{filters}` expands to a safe WHERE clause. |
| `verified_sql` | Optional retry SQL template (defaults to `first_pass_sql`). This is the analyst's second-pass query; the protocol's *independent* method is always the Python row walk below, so distinctness is engine-level (SQL vs Python), not between the two SQL templates. |
| `independent` | A Python row walk (`count`, `sum`, `avg`) or a composition of walks (`ratio`, `difference`). See examples below. |
| `keywords` | Phrases the question parser uses to identify this metric. |
| `statuses` | Status words valid for this domain (e.g. `open`, `closed`). |
| `pack_name` | Optional explicit pack name; defaults to `declared_<metric>`. |

`{filters}` is the **only** placeholder permitted in SQL templates. Its values
come from the closed-vocabulary intent parser and are quote-escaped; forbidden
SQL keywords are rejected at load time.

## Ratios and differences

`ratio` divides `numerator` by `denominator`. For example, this contract counts
each selected order once, including orders with no refunds. The SQL aggregates
refunds separately so multiple refunds cannot inflate the order count.

```json
{
  "metrics": [{
    "name": "refunds_per_order",
    "requires": ["orders", "refunds"],
    "filter_table": "orders",
    "first_pass_sql": "WITH selected AS (SELECT order_id FROM orders WHERE {filters}) SELECT 1.0 * (SELECT COALESCE(SUM(amount), 0) FROM refunds JOIN selected USING(order_id)) / NULLIF(COUNT(*), 0) AS value FROM selected",
    "independent": {
      "op": "ratio",
      "numerator": {"op": "sum", "table": "refunds", "field": "amount", "join_key": "order_id"},
      "denominator": {"op": "count", "table": "orders"}
    }
  }]
}
```

`difference` subtracts `right` from `left`. For orders with a `gross` column,
this `independent` spec computes gross sales less refunds:

```json
{
  "op": "difference",
  "left": {"op": "sum", "table": "orders", "field": "gross"},
  "right": {"op": "sum", "table": "refunds", "field": "amount", "join_key": "order_id"}
}
```

To compute net sales per order, use that difference as the ratio's `numerator`
and update the SQL to match. Contracts allow two levels of composition: the
outer operation and one nested operation per operand. Deeper expressions are
rejected at load time.

All operands share the same parent rows, filtered by segment, inclusive start
and end dates, status and region. Each aggregate names a `table` in `requires`.
For a child table, `join_key` names a column shared with the parent. Use `field`
for `sum` and `avg`; `count` operands count rows. Empty sums and counts are zero.
An empty average or zero denominator raises `ValueError("no data for <metric>")`.
Only the final result is rounded, to six decimal places.

## What is enforced

A declared metric gets the full protocol: intent guardrails, SQL sandbox,
`uses_dataset` authorizer check, fresh randomly perturbed challenge copies with
independent-recompute binding at acceptance and in `verify_receipt`, and the
tamper-evident event log. See `tests/test_metric_contracts_config.py` for a
complete third-party schema run (`tickets`) end to end.

## Arbitrary CSV uploads

`CROSSCHECK_METRIC_CONTRACTS=/path/to/contracts.json` also unlocks arbitrary CSV
schemas through `POST /api/datasets`: upload tables matching `requires`, with the
`filter_table` carrying `segment` and `created_at` and the child `join_key` column
present. Uploads are still capped at 8 MB / 100k rows per table, require safe SQL
identifiers and unique primary keys, and are refused with an actionable error when
no declared contract supports their shape.

## Limitations

- Both methods in a contract are authored by the same configurator: this proves
  derivation and disagreement recovery, not organisational independence.
- Each child table must join directly to `filter_table`. Deeper join graphs
  still need a flattened table or a Python `MetricDefinition`.
- Derivation challenge copies scale numeric columns to prove the SQL tracks the
  data, so predicates on numeric columns are outside the supported contract DSL;
  filters are text/date columns (`segment`, `status`, `region`, `created_at`).
- Offline adjudication uses its built-in revenue/rules; declared metrics fall
  back to the recorded artifacts rather than pretending a built-in diagnosis.
