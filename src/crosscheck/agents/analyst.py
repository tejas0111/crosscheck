"""Analyst: writes an executable query and states the number it produced.

Offline policy (no model configured): a deterministic SQL planner. Its first attempt
is deliberately the *ordinary* query people write - aggregate after joining - and the
retry uses pre-aggregation. The policy never invents a number: every value comes from
executing the query in the sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..llm.base import ModelError
from ..llm.prompts import analyst_system, analyst_user
from ..metrics import custom_metric, metric_label, metric_unit
from ..models import Proposal, SubQuestion
from ..tools.sql import SQLError, SQLResult
from .base import Agent, AgentError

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
    status = filters.get("status")
    if status:
        parts.append(f"{alias}.status = '{_safe(status)}'")
    region = filters.get("region")
    if region:
        parts.append(f"{alias}.region = '{_safe(region)}'")
    return ("WHERE " + " AND ".join(parts)) if parts else ""


def naive_revenue_sql(filters: dict[str, str]) -> str:
    """The query almost everyone writes first: join, then aggregate."""
    return _joined_sql(
        filters,
        "ROUND(SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0)), 2) AS net_revenue",
    )


def _joined_sql(filters: dict[str, str], expression: str) -> str:
    return (
        f"SELECT {expression}\n"
        "FROM order_items oi\n"
        "JOIN orders o ON o.order_id = oi.order_id\n"
        "LEFT JOIN refunds r ON r.order_id = oi.order_id\n"
        f"{_where(filters)}\n"
    )


def rigorous_revenue_sql(filters: dict[str, str]) -> str:
    """The fix: aggregate each many-side to one row per order first, then combine."""
    return _per_order_sql(
        filters, "ROUND(SUM(i.items) - SUM(COALESCE(rf.refunds, 0)), 2) AS net_revenue"
    )


def _per_order_sql(filters: dict[str, str], expression: str) -> str:
    return (
        "WITH item_totals AS (\n"
        "  SELECT order_id, SUM(qty * unit_price) AS items\n"
        "  FROM order_items GROUP BY order_id\n"
        "),\n"
        "refund_totals AS (\n"
        "  SELECT order_id, SUM(amount) AS refunds\n"
        "  FROM refunds GROUP BY order_id\n"
        ")\n"
        f"SELECT {expression}\n"
        "FROM item_totals i\n"
        "JOIN orders o ON o.order_id = i.order_id\n"
        "LEFT JOIN refund_totals rf ON rf.order_id = i.order_id\n"
        f"{_where(filters)}\n"
    )


def naive_order_count_sql(filters: dict[str, str]) -> str:
    """The count everyone writes first: COUNT(*) over the joined rows."""
    return (
        "SELECT COUNT(*) AS order_count\n"
        "FROM order_items oi\n"
        "JOIN orders o ON o.order_id = oi.order_id\n"
        "LEFT JOIN refunds r ON r.order_id = oi.order_id\n"
        f"{_where(filters)}\n"
    )


def rigorous_order_count_sql(filters: dict[str, str]) -> str:
    """The fix for counting: count distinct entities, not rows."""
    return (
        "SELECT COUNT(DISTINCT o.order_id) AS order_count\n"
        "FROM order_items oi\n"
        "JOIN orders o ON o.order_id = oi.order_id\n"
        "LEFT JOIN refunds r ON r.order_id = oi.order_id\n"
        f"{_where(filters)}\n"
    )


def naive_aov_sql(filters: dict[str, str]) -> str:
    """Average order value from the inflated sum over the inflated row count."""
    return (
        "SELECT ROUND((SUM(oi.qty * oi.unit_price) - SUM(COALESCE(r.amount, 0))) "
        "/ COUNT(*), 2) AS avg_order_value\n"
        "FROM order_items oi\n"
        "JOIN orders o ON o.order_id = oi.order_id\n"
        "LEFT JOIN refunds r ON r.order_id = oi.order_id\n"
        f"{_where(filters)}\n"
    )


def rigorous_aov_sql(filters: dict[str, str]) -> str:
    """Aggregate per order first, then average the per-order net."""
    return (
        "WITH item_totals AS (\n"
        "  SELECT order_id, SUM(qty * unit_price) AS items\n"
        "  FROM order_items GROUP BY order_id\n"
        "),\n"
        "refund_totals AS (\n"
        "  SELECT order_id, SUM(amount) AS refunds\n"
        "  FROM refunds GROUP BY order_id\n"
        "),\n"
        "order_totals AS (\n"
        "  SELECT i.order_id, i.items - COALESCE(rf.refunds, 0) AS net\n"
        "  FROM item_totals i\n"
        "  LEFT JOIN refund_totals rf ON rf.order_id = i.order_id\n"
        ")\n"
        "SELECT ROUND(SUM(t.net) / COUNT(*), 2) AS avg_order_value\n"
        "FROM order_totals t\n"
        "JOIN orders o ON o.order_id = t.order_id\n"
        f"{_where(filters)}\n"
    )


def _account_where(filters: dict[str, str]) -> str:
    parts: list[str] = []
    segment = filters.get("segment")
    if segment and segment in KNOWN_SEGMENTS:
        parts.append(f"a.segment = '{_safe(segment)}'")
    region = filters.get("region")
    if region:
        parts.append(f"a.region = '{_safe(region)}'")
    return ("WHERE " + " AND ".join(parts)) if parts else ""


def _and_account(filters: dict[str, str]) -> str:
    where = _account_where(filters)
    return " AND " + where[6:] if where else ""


def naive_mrr_sql(filters: dict[str, str]) -> str:
    """The first query: sum every subscription row."""
    return (
        "SELECT ROUND(SUM(s.mrr), 2) AS mrr\n"
        "FROM subscriptions s\n"
        "JOIN accounts a ON a.account_id = s.account_id\n"
        f"{_account_where(filters)}\n"
    )


def rigorous_mrr_sql(filters: dict[str, str]) -> str:
    """The fix: MRR is point in time - take the latest row per account."""
    return (
        "WITH ranked AS (\n"
        "  SELECT account_id, mrr,\n"
        "         ROW_NUMBER() OVER (\n"
        "           PARTITION BY account_id\n"
        "           ORDER BY effective_at DESC, CAST(subscription_id AS TEXT) DESC\n"
        "         ) AS rn\n"
        "  FROM subscriptions\n"
        ")\n"
        "SELECT ROUND(SUM(r.mrr), 2) AS mrr\n"
        "FROM ranked r\n"
        "JOIN accounts a ON a.account_id = r.account_id\n"
        f"WHERE r.rn = 1{_and_account(filters)}\n"
    )


def naive_sql(metric: str, filters: dict[str, str]) -> str:
    custom = custom_metric(metric)
    if custom is not None:
        return custom.first_pass_sql(filters)
    if metric == "mrr":
        return naive_mrr_sql(filters)
    if metric == "order_count":
        return naive_order_count_sql(filters)
    if metric == "aov":
        return naive_aov_sql(filters)
    if metric == "refund_rate":
        return _joined_sql(
            filters,
            "COALESCE(ROUND(1.0 * SUM(r.amount) / NULLIF(SUM(oi.qty * oi.unit_price), 0) "
            "* 100, 2), 0.0) AS refund_rate",
        )
    return naive_revenue_sql(filters)


def rigorous_sql(metric: str, filters: dict[str, str]) -> str:
    custom = custom_metric(metric)
    if custom is not None:
        return custom.verified_sql(filters)
    if metric == "mrr":
        return rigorous_mrr_sql(filters)
    if metric == "order_count":
        return rigorous_order_count_sql(filters)
    if metric == "aov":
        return rigorous_aov_sql(filters)
    if metric == "refund_rate":
        return _per_order_sql(
            filters,
            "COALESCE(ROUND(1.0 * SUM(rf.refunds) / NULLIF(SUM(i.items), 0) * 100, 2), "
            "0.0) AS refund_rate",
        )
    return rigorous_revenue_sql(filters)


@dataclass
class Proposed:
    proposal: Proposal
    sql_result: SQLResult


class Analyst(Agent):
    role = "analyst"

    def _schema(self) -> str:
        dataset = self.toolbox.dataset
        return ", ".join(
            f"{table}({', '.join(dataset.columns_for(table))})"
            for table in dataset.table_names
        )

    def propose(
        self,
        sub_question: SubQuestion,
        critique: str | None = None,
        attempt: int = 0,
        culprit: str | None = None,
    ) -> Proposed:
        if self.online:
            from ..metrics import metric_catalog_entry

            definition_info = metric_catalog_entry(sub_question.metric)

            def system_prompt() -> str:
                return analyst_system(
                    self._schema(), sub_question.metric, definition_info
                )

            try:
                proposal = self._ask(
                    Proposal,
                    system_prompt(),
                    analyst_user(sub_question.question, sub_question.filters, critique),
                )
                result = self.toolbox.run_sql(proposal.sql)
                return Proposed(proposal=proposal, sql_result=result)
            except SQLError as exc:
                # The database's own error is the best critique: give it back once.
                try:
                    proposal = self._ask(
                        Proposal,
                        system_prompt(),
                        analyst_user(
                            sub_question.question,
                            sub_question.filters,
                            f"The SQL failed: {exc}. Fix the query.",
                        ),
                    )
                    result = self.toolbox.run_sql(proposal.sql)
                    return Proposed(proposal=proposal, sql_result=result)
                except (ModelError, AgentError, SQLError) as repair_exc:
                    if not self._can_fallback(repair_exc):
                        raise
            except (ModelError, AgentError) as exc:
                if not self._can_fallback(exc):
                    raise

        filters = sub_question.filters
        critique_text = (critique or "").strip()
        # The retry is a response to the ruling, not to the attempt counter: only a
        # critique that identifies a problem with the query justifies rewriting it.
        targets_query = any(
            word in critique_text.lower()
            for word in (
                # row-multiplication hazards (orders/refunds fan-out) ...
                "join",
                "fan-out",
                "fanout",
                "duplicate",
                "aggregat",
                "per order",
                "distinct",
                "row count",
                # ... and point-in-time hazards (subscription history)
                "latest",
                "point-in-time",
                "history",
                "partition",
                "per account",
                "sum",
            )
        )
        revise = attempt > 0 and (
            culprit == "analyst"
            or (culprit is None and bool(critique_text) and targets_query)
        )
        sql = rigorous_sql(sub_question.metric, filters) if revise else naive_sql(
            sub_question.metric, filters
        )
        result = self.toolbox.run_sql(sql)
        value = float(result.scalar() or 0.0)
        if attempt == 0:
            reasoning = "First-pass query: joined the detail tables before aggregating."
        elif revise:
            reasoning = f"Revised after the ruling: {critique_text[:140]}"
        else:
            reasoning = (
                "Kept the query: the ruling did not identify a change to it "
                f"({critique_text[:120]})."
            )
        from ..tools.recompute import format_value

        metric = sub_question.metric
        return Proposed(
            proposal=Proposal(
                claim=(
                    f"{metric_label(metric)} is "
                    f"{format_value(metric, value, with_unit=metric == 'refund_rate')}"
                ),
                value=value,
                unit=metric_unit(metric) or "USD",
                sql=sql,
                reasoning=reasoning,
            ),
            sql_result=result,
        )
