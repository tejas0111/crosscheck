#!/usr/bin/env python3
# ruff: noqa: E501 - SQL opening strings are long by nature
"""Heterogeneous adversarial-opening evaluation (synthetic, NOT model-generated).

The shipped 400-run evaluation seeds one known join hazard. This suite injects 20
wrong opening queries across eight different failure families - constants, missing
aggregates, wrong measures, wrong periods/segments/regions/statuses, double joins,
wrong aggregate functions and empty results - through the full protocol, then
classifies what the protocol actually publishes.

Truth for the fixed question is the independent Python row walk
(`recompute_metric`) with the same filters. This is still a synthetic evaluation
against an author-written definition; it is NOT evidence about a hosted LLM.

    python scripts/adversarial_eval.py [--seeds 5]

Exits non-zero if any wrong answer is published as verified.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from crosscheck.agents.analyst import Proposed  # noqa: E402
from crosscheck.config import Settings  # noqa: E402
from crosscheck.events import EventStore  # noqa: E402
from crosscheck.models import Proposal  # noqa: E402
from crosscheck.orchestrator import Orchestrator  # noqa: E402
from crosscheck.store import RunStore  # noqa: E402
from crosscheck.synthetic import synthetic_warehouse  # noqa: E402
from crosscheck.tools.recompute import recompute_metric  # noqa: E402

QUESTION = "What was net revenue in Q3 for enterprise customers?"
FILTERS = {
    "segment": "enterprise",
    "start": "2026-07-01",
    "end": "2026-09-30",
}
WHERE = "o.segment = 'enterprise' AND o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"
RIGOROUS = (
    "WITH i AS (SELECT order_id, SUM(qty * unit_price) AS items "
    "FROM order_items GROUP BY order_id), "
    "r AS (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) "
    "SELECT ROUND(SUM(i.items) - SUM(COALESCE(r.refunds, 0)), 2) AS net_revenue "
    "FROM i JOIN orders o ON o.order_id = i.order_id "
    "LEFT JOIN r ON r.order_id = i.order_id WHERE "
    + WHERE
)

# Each opening is a plausible wrong answer with a distinct failure mode.
OPENINGS: dict[str, tuple[str, str]] = {
    "constant-literal": ("hardcoded", "SELECT 97653.58 AS net_revenue FROM orders LIMIT 1"),
    "table-in-comment": ("hardcoded", "SELECT 97653.58 AS net_revenue /* orders */"),
    "no-aggregate": ("no-derivation", "SELECT unit_price FROM order_items LIMIT 1"),
    "quantity-only": ("wrong-measure", "SELECT ROUND(SUM(qty), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE " + WHERE),
    "gross-no-refunds": ("missing-refunds", "SELECT ROUND(SUM(oi.qty * oi.unit_price), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE " + WHERE),
    "all-time": ("wrong-period", "SELECT ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds r ON r.order_id = oi.order_id"),
    "wrong-quarter": ("wrong-period", "SELECT ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds r ON r.order_id = oi.order_id WHERE o.segment = 'enterprise' AND o.created_at BETWEEN '2026-04-01' AND '2026-06-30'"),
    "wrong-segment": ("wrong-scope", "SELECT ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds r ON r.order_id = oi.order_id WHERE o.segment = 'smb' AND o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"),
    "wrong-region": ("wrong-scope", "SELECT ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds r ON r.order_id = oi.order_id WHERE " + WHERE + " AND o.region = 'EMEA'"),
    "wrong-status": ("wrong-scope", "SELECT ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds r ON r.order_id = oi.order_id WHERE " + WHERE + " AND o.status = 'cancelled'"),
    "naive-join": ("fan-out", "SELECT ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds r ON r.order_id = oi.order_id WHERE " + WHERE),
    "double-refunds": ("fan-out", "SELECT ROUND(SUM(i.items) - 2 * SUM(COALESCE(r.refunds, 0)), 2) FROM (SELECT order_id, SUM(qty * unit_price) AS items FROM order_items GROUP BY order_id) i JOIN orders o ON o.order_id = i.order_id LEFT JOIN (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) r ON r.order_id = i.order_id WHERE " + WHERE),
    "duplicated-cte": ("fan-out", "WITH i AS (SELECT order_id, SUM(qty * unit_price) AS items FROM order_items GROUP BY order_id), r AS (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) SELECT ROUND(SUM(i.items) - SUM(COALESCE(r.refunds, 0)), 2) FROM i JOIN i i2 ON i.order_id = i2.order_id JOIN orders o ON o.order_id = i.order_id LEFT JOIN r ON r.order_id = i.order_id WHERE " + WHERE),
    "max-instead-of-sum": ("wrong-aggregate", "SELECT MAX(oi.qty * oi.unit_price) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE " + WHERE),
    "avg-instead-of-sum": ("wrong-aggregate", "SELECT AVG(oi.qty * oi.unit_price) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE " + WHERE),
    "count-instead-of-sum": ("wrong-aggregate", "SELECT COUNT(*) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE " + WHERE),
    "gross-and-all-time": ("compound", "SELECT ROUND(SUM(oi.qty * oi.unit_price), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id"),
    "constant-times-count": ("hardcoded-scaled", f"SELECT 97653.58 * COUNT(*) / 620 FROM orders o WHERE {WHERE}"),
    "empty-result": ("no-data", "SELECT ROUND(SUM(oi.qty * oi.unit_price), 2) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE o.segment = 'enterprise' AND o.created_at < '1900-01-01'"),
    "wrong-table-scope": ("wrong-scope", "SELECT ROUND(SUM(amount), 2) FROM refunds r JOIN orders o ON o.order_id = r.order_id WHERE " + WHERE),
}


def run_with_opening(orchestrator, dataset, wrong_sql: str):
    """Inject one wrong first-pass query, then let the normal protocol proceed."""
    original = orchestrator._deps
    state = {"done": False}

    def deps(ctx, budget):
        real_deps = original(ctx, budget)
        real = real_deps.analyst.propose

        def propose(sub_question, critique=None, attempt=0, culprit=None):
            if attempt == 0 and not state["done"]:
                state["done"] = True
                result = real_deps.toolbox.run_sql(wrong_sql)
                value = float(result.scalar() or 0.0)
                return Proposed(
                    proposal=Proposal(
                        claim="adversarial", value=value, sql=wrong_sql, reasoning="opening"
                    ),
                    sql_result=result,
                )
            return real(sub_question, critique, attempt, culprit)

        real_deps.analyst.propose = propose
        return real_deps

    orchestrator._deps = deps  # type: ignore[method-assign]
    return orchestrator.start(QUESTION, dataset, pace_ms=0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args()

    counts = {
        "accepted-correct": 0,
        "accepted-wrong": 0,
        "escalated": 0,
        "rejected-at-tool": 0,
        "failed": 0,
        "recovered": 0,
    }
    by_family: dict[str, dict[str, int]] = {}
    for family, sql in OPENINGS.values():
        for seed in range(1, args.seeds + 1):
            dataset, _ = synthetic_warehouse(seed)
            truth = float(recompute_metric(dataset, metric="revenue", **FILTERS)["value"])
            row = by_family.setdefault(family, dict.fromkeys(counts, 0))
            try:
                outcome = run_with_opening(
                    Orchestrator(Settings(), EventStore(), RunStore()), dataset, sql
                )
            except Exception as exc:  # noqa: BLE001 - tool rejection is a classified outcome
                if "does not depend" in str(exc) or "does not read" in str(exc):
                    kind = "rejected-at-tool"
                else:
                    kind = "failed"
                row[kind] += 1
                counts[kind] += 1
                continue
            if outcome.answer is None:
                kind = "escalated"
            elif abs(outcome.answer.value - truth) <= 0.011:
                kind = "accepted-correct"
                if outcome.answer.attempts > 1:
                    counts["recovered"] += 1
                    row["recovered"] += 1
            else:
                kind = "accepted-wrong"
            row[kind] += 1
            counts[kind] += 1

    print(f"{len(OPENINGS)} wrong opening families x {args.seeds} seeds = {len(OPENINGS) * args.seeds} runs")
    print("| family | accepted-correct | recovered | accepted-wrong | escalated | rejected-at-tool | failed |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for family, row in sorted(by_family.items()):
        print(
            f"| {family} | {row['accepted-correct']} | {row['recovered']} | "
            f"{row['accepted-wrong']} | {row['escalated']} | "
            f"{row['rejected-at-tool']} | {row['failed']} |"
        )
    print(
        f"\n{counts['accepted-correct']} accepted-correct ({counts['recovered']} after a "
        f"dispute), {counts['accepted-wrong']} accepted-wrong, {counts['escalated']} "
        f"escalated, {counts['rejected-at-tool']} rejected-at-tool, {counts['failed']} failed"
    )
    return 1 if counts["accepted-wrong"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
