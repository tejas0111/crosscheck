"""Analyst: writes an executable query and states the number it produced.

Offline policy (no model configured): a deterministic SQL planner. Its first attempt
is deliberately the *ordinary* query people write - aggregate after joining - and the
retry uses pre-aggregation. The policy never invents a number: every value comes from
executing the query in the sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..llm.prompts import analyst_system, analyst_user
from ..models import Proposal, SubQuestion
from ..tools.sql import SQLResult
from .base import Agent

KNOWN_SEGMENTS = {"enterprise", "midmarket", "smb"}


def _safe(value: str) -> str:
    return value.replace("'", "''")


def _where(filters: dict[str, str], alias: str = "o") -> str:
    parts: list[str] = []
    segment = filters.get("segment")
    if segment and segment in KNOWN_SEGMENTS:
        parts.append(f"{alias}.segment = '{_safe(segment)}'")
    start = filters.get("start")
    if start:
        parts.append(f"{alias}.created_at >= '{_safe(start)}'")
    end = filters.get("end")
    if end:
        parts.append(f"{alias}.created_at <= '{_safe(end)}'")
    return ("WHERE " + " AND ".join(parts)) if parts else ""


def naive_revenue_sql(filters: dict[str, str]) -> str:
    """The query almost everyone writes first: join, then aggregate."""
    return (
        "SELECT ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) "
        "AS net_revenue\n"
        "FROM order_items oi\n"
        "JOIN orders o ON o.order_id = oi.order_id\n"
        "LEFT JOIN refunds r ON r.order_id = oi.order_id\n"
        f"{_where(filters)}\n"
    )


def rigorous_revenue_sql(filters: dict[str, str]) -> str:
    """The fix: aggregate each many-side to one row per order first, then combine."""
    return (
        "WITH item_totals AS (\n"
        "  SELECT order_id, SUM(qty * unit_price) AS items\n"
        "  FROM order_items GROUP BY order_id\n"
        "),\n"
        "refund_totals AS (\n"
        "  SELECT order_id, SUM(amount) AS refunds\n"
        "  FROM refunds GROUP BY order_id\n"
        ")\n"
        "SELECT ROUND(SUM(i.items) - SUM(COALESCE(rf.refunds, 0)), 2) AS net_revenue\n"
        "FROM item_totals i\n"
        "JOIN orders o ON o.order_id = i.order_id\n"
        "LEFT JOIN refund_totals rf ON rf.order_id = i.order_id\n"
        f"{_where(filters)}\n"
    )


@dataclass
class Proposed:
    proposal: Proposal
    sql_result: SQLResult


class Analyst(Agent):
    role = "analyst"

    def propose(
        self, sub_question: SubQuestion, critique: str | None = None, attempt: int = 0
    ) -> Proposed:
        if self.online:
            proposal = self._ask(
                Proposal,
                analyst_system(),
                analyst_user(sub_question.question, sub_question.filters, critique),
            )
            result = self.toolbox.run_sql(proposal.sql)
            return Proposed(proposal=proposal, sql_result=result)

        filters = sub_question.filters
        sql = naive_revenue_sql(filters) if attempt == 0 else rigorous_revenue_sql(filters)
        result = self.toolbox.run_sql(sql)
        value = float(result.scalar() or 0.0)
        reasoning = (
            "First-pass query: joined the refunds table before aggregating."
            if attempt == 0
            else "Revised query: pre-aggregated items and refunds to one row per order."
        )
        return Proposed(
            proposal=Proposal(
                claim=f"Net revenue is ${value:,.2f}",
                value=value,
                unit="USD",
                sql=sql,
                reasoning=reasoning,
            ),
            sql_result=result,
        )
