#!/usr/bin/env python3
"""Shadow-mode evaluation: does the protocol ever accept a wrong answer?

For each plan-built dataset the answer is known by construction, so every run is
classified as accepted-correct, **accepted-wrong (a false accept)**, escalated or
failed. The false-accept count is the number that matters: an accepted wrong
answer is the failure the product exists to prevent.

    python scripts/evaluate.py [--seeds 20]

Exits non-zero if any wrong answer was accepted.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from crosscheck.agents.analyst import Proposed, rigorous_sql  # noqa: E402
from crosscheck.config import Settings  # noqa: E402
from crosscheck.events import EventStore  # noqa: E402
from crosscheck.models import Proposal  # noqa: E402
from crosscheck.orchestrator import Orchestrator  # noqa: E402
from crosscheck.store import RunStore  # noqa: E402
from crosscheck.synthetic import synthetic_saas, synthetic_warehouse  # noqa: E402

QUESTIONS = {
    "revenue": "What was net revenue?",
    "order_count": "How many orders were there?",
    "aov": "What was the average order value?",
}


def duckdb_value(dataset, sql: str) -> float | None:
    """The same query in a second engine, or None when DuckDB is not installed."""
    try:
        import duckdb
    except ImportError:
        return None
    conn = duckdb.connect()
    try:
        for table, rows in dataset.tables.items():
            columns = dataset.columns_for(table)
            types = []
            for column in columns:
                values = [row.get(column) for row in rows]
                if values and all(isinstance(v, int) for v in values):
                    types.append(f'"{column}" BIGINT')
                elif values and all(isinstance(v, (int, float)) for v in values):
                    types.append(f'"{column}" DOUBLE')
                else:
                    types.append(f'"{column}" VARCHAR')
            conn.execute(f'CREATE TABLE "{table}" ({", ".join(types)})')
            if rows:
                placeholders = ", ".join("?" for _ in columns)
                conn.executemany(
                    f'INSERT INTO "{table}" VALUES ({placeholders})',
                    [tuple(row.get(c) for c in columns) for row in rows],
                )
        return float(conn.execute(sql).fetchone()[0] or 0.0)
    finally:
        conn.close()


# Opening queries that are wrong in different ways from the policy's own naive one.
ADVERSARIAL = {
    "gross (no refunds)": (
        "SELECT ROUND(SUM(oi.qty * oi.unit_price), 2) FROM order_items oi "
        "JOIN orders o ON o.order_id = oi.order_id "
        "WHERE o.segment = 'enterprise' AND o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"
    ),
    "all time": (
        "WITH i AS (SELECT order_id, SUM(qty * unit_price) AS items "
        "FROM order_items GROUP BY order_id), "
        "r AS (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) "
        "SELECT ROUND(SUM(i.items) - SUM(COALESCE(r.refunds, 0)), 2) FROM i "
        "JOIN orders o ON o.order_id = i.order_id LEFT JOIN r ON r.order_id = i.order_id"
    ),
    "wrong segment": (
        "WITH i AS (SELECT order_id, SUM(qty * unit_price) AS items "
        "FROM order_items GROUP BY order_id), "
        "r AS (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) "
        "SELECT ROUND(SUM(i.items) - SUM(COALESCE(r.refunds, 0)), 2) FROM i "
        "JOIN orders o ON o.order_id = i.order_id LEFT JOIN r ON r.order_id = i.order_id "
        "WHERE o.segment = 'smb' AND o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"
    ),
}
QUESTION = "What was net revenue in Q3 for enterprise customers?"


def run_with_a_wrong_first_query(orchestrator, dataset, wrong_sql: str):
    """Let the analyst open with someone else's wrong query, then behave normally."""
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
                        claim="adversarial", value=value, sql=wrong_sql, reasoning="wrong"
                    ),
                    sql_result=result,
                )
            return real(sub_question, critique, attempt, culprit)

        real_deps.analyst.propose = propose
        return real_deps

    orchestrator._deps = deps  # type: ignore[method-assign]
    return orchestrator.start(QUESTION, dataset, pace_ms=0)


def classify(truth: float, outcome) -> str:
    if outcome.status.value == "FAILED":
        return "failed"
    if outcome.answer is None:
        return "escalated"
    return "accepted-correct" if abs(outcome.answer.value - truth) <= 0.011 else "accepted-wrong"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=20)
    args = parser.parse_args()

    counts = {"accepted-correct": 0, "accepted-wrong": 0, "escalated": 0, "failed": 0}
    disputed = 0
    cross_checked = 0
    cross_disagreements = 0

    def cross_engine(dataset, metric: str, answer: float) -> None:
        nonlocal cross_checked, cross_disagreements
        value = duckdb_value(dataset, rigorous_sql(metric, {}))
        if value is None:
            return
        cross_checked += 1
        if abs(value - answer) > 0.011:
            cross_disagreements += 1
    per_metric: dict[str, dict[str, int]] = {
        metric: dict.fromkeys(counts, 0) for metric in (*QUESTIONS, "mrr")
    }
    for seed in range(1, args.seeds + 1):
        dataset, truth = synthetic_warehouse(seed)
        for metric, question in QUESTIONS.items():
            orchestrator = Orchestrator(Settings(), EventStore(), RunStore())
            try:
                outcome = orchestrator.start(question, dataset, pace_ms=0)
            except Exception:  # noqa: BLE001 - a crash is a "failed", not a traceback
                per_metric[metric]["failed"] += 1
                counts["failed"] += 1
                continue
            verdict = classify(truth[metric], outcome)
            per_metric[metric][verdict] += 1
            counts[verdict] += 1
            disputed += bool(outcome.answer and outcome.answer.attempts > 1)
            if verdict == "accepted-correct":
                cross_engine(dataset, metric, outcome.answer.value)

        saas, expected_mrr = synthetic_saas(seed)
        orchestrator = Orchestrator(Settings(), EventStore(), RunStore())
        try:
            outcome = orchestrator.start("What is MRR?", saas, pace_ms=0)
        except Exception:  # noqa: BLE001
            per_metric["mrr"]["failed"] += 1
            counts["failed"] += 1
            continue
        verdict = classify(expected_mrr, outcome)
        per_metric["mrr"][verdict] += 1
        counts[verdict] += 1
        disputed += bool(outcome.answer and outcome.answer.attempts > 1)
        if verdict == "accepted-correct":
            cross_engine(saas, "mrr", outcome.answer.value)

    print("| metric | accepted-correct | accepted-wrong | escalated | failed |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for metric, row in per_metric.items():
        print(
            f"| {metric} | {row['accepted-correct']} | {row['accepted-wrong']} | "
            f"{row['escalated']} | {row['failed']} |"
        )
    adversarial_runs = 0
    adversarial_wrong = 0
    from crosscheck.tools.recompute import recompute_metric

    for seed in range(1, min(args.seeds, 5) + 1):
        dataset, _ = synthetic_warehouse(seed)
        # The wrong-first-query runs ask the Q3 enterprise question, so their truth
        # must be the Q3 enterprise net revenue, not the all-time plan total.
        truth = float(
            recompute_metric(
                dataset,
                metric="revenue",
                segment="enterprise",
                start="2026-07-01",
                end="2026-09-30",
            )["value"]
        )
        for wrong_sql in ADVERSARIAL.values():
            outcome = run_with_a_wrong_first_query(
                Orchestrator(Settings(), EventStore(), RunStore()), dataset, wrong_sql
            )
            adversarial_runs += 1
            if outcome.answer is not None and abs(outcome.answer.value - truth) > 0.011:
                adversarial_wrong += 1
    print(
        f"adversarial openings: {adversarial_runs} runs with a deliberately different wrong "
        f"first query, {adversarial_wrong} accepted wrong"
    )

    accepted = counts["accepted-correct"] + counts["accepted-wrong"]
    rate = counts["accepted-wrong"] / accepted if accepted else 0.0
    print(
        f"\n{accepted} accepted, {counts['accepted-wrong']} wrong "
        f"(false-accept rate {rate:.1%}), {counts['escalated']} escalated, "
        f"{counts['failed']} failed; {disputed} needed a dispute and retry; "
        f"{cross_disagreements} of {cross_checked} accepted answers disagreed with DuckDB"
    )
    return 1 if counts["accepted-wrong"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
