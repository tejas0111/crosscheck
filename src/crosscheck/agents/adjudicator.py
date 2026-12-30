"""Adjudicator: decides which side is at fault when methods disagree.

Offline policy: rules over the artifacts only - it compares the analyst's number with
the value a naive join would have produced and the verifier's number with the row-level
total. If the evidence is not decisive it refuses to guess and the run escalates.
"""

from __future__ import annotations

from collections import defaultdict

from ..dataset import Dataset
from ..llm.base import ModelError
from ..llm.prompts import adjudicator_system, adjudicator_user
from ..metrics import custom_metric
from ..models import Challenge, Proposal, Ruling, SubQuestion
from ..tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from ..tools.sql import SQLResult, SQLSandbox
from .base import Agent, AgentError


class Adjudicator(Agent):
    role = "adjudicator"

    def adjudicate(
        self,
        sub_question: SubQuestion,
        proposal: Proposal,
        sql_result: SQLResult,
        challenge: Challenge,
    ) -> Ruling:
        if self.online:
            try:
                model_ruling = self._ask(
                    Ruling,
                    adjudicator_system(),
                    adjudicator_user(
                        sub_question.question, proposal, sql_result.to_dict(), challenge.detail
                    ),
                )
                return self._ground(model_ruling, proposal, challenge, sub_question)
            except (ModelError, AgentError) as exc:
                if not self._can_fallback(exc):
                    raise
        return self._rule(proposal, challenge, sub_question)

    def _ground(
        self, ruling: Ruling, proposal: Proposal, challenge: Challenge, sub_question: SubQuestion
    ) -> Ruling:
        """Cross-check a model's ruling against the numbers before it can drive a retry."""
        reference = self._rule(proposal, challenge, sub_question)
        if reference.actionable and ruling.culprit != reference.culprit:
            return ruling.model_copy(
                update={
                    "culprit": reference.culprit,
                    "actionable": True,
                    "critique": (
                        f"{ruling.critique} [grounded: the artifacts name "
                        f"{reference.culprit}, not {ruling.culprit}. {reference.critique}]"
                    ),
                }
            )
        return ruling

    @staticmethod
    def _naive_join_value(dataset: Dataset, metric: str, filters: dict[str, str]) -> float:
        """What the ordinary joined query would return, computed here in Python.

        The adjudicator's own third computation: it neither runs the analyst's SQL
        nor reads the verifier's evidence payload.
        """
        segment, start = filters.get("segment"), filters.get("start")
        end, status = filters.get("end"), filters.get("status")
        region = filters.get("region")

        if metric == "mrr":
            accounts = {
                str(a["account_id"])
                for a in dataset.table("accounts")
                if (not segment or a.get("segment") == segment)
                and (not region or a.get("region") == region)
            }
            return round(
                sum(
                    float(s["mrr"])
                    for s in dataset.table("subscriptions")
                    if str(s["account_id"]) in accounts
                ),
                2,
            )

        orders: set[str] = set()
        for order in dataset.table("orders"):
            if segment and order.get("segment") != segment:
                continue
            created = str(order.get("created_at", ""))
            if start and created < start:
                continue
            if end and created > end:
                continue
            if status and order.get("status") != status:
                continue
            if region and order.get("region") != region:
                continue
            orders.add(str(order["order_id"]))

        item_rows: dict[str, int] = defaultdict(int)
        item_total: dict[str, float] = defaultdict(float)
        for item in dataset.table("order_items"):
            oid = str(item["order_id"])
            if oid in orders:
                item_rows[oid] += 1
                item_total[oid] += float(item["qty"]) * float(item["unit_price"])
        refund_rows: dict[str, int] = defaultdict(int)
        refund_total: dict[str, float] = defaultdict(float)
        for refund in dataset.table("refunds"):
            oid = str(refund["order_id"])
            if oid in orders:
                refund_rows[oid] += 1
                refund_total[oid] += float(refund["amount"])

        naive_rows = 0
        naive_items = 0.0
        naive_refunds = 0.0
        for oid in orders:
            rows = item_rows.get(oid, 0)
            repeats = max(1, refund_rows.get(oid, 0))
            naive_rows += rows * repeats
            naive_items += item_total.get(oid, 0.0) * repeats
            naive_refunds += refund_total.get(oid, 0.0) * rows
        naive_net = naive_items - naive_refunds
        if metric == "order_count":
            return float(naive_rows)
        if metric == "aov":
            return round(naive_net / naive_rows, 2) if naive_rows else 0.0
        if metric == "refund_rate":
            return round(naive_refunds / naive_items * 100, 2) if naive_items else 0.0
        return round(naive_net, 2)

    BUILTIN_METRICS = frozenset({"revenue", "order_count", "aov", "refund_rate", "mrr"})

    def _own_numbers(self, sub_question: SubQuestion) -> tuple[float | None, float | None]:
        """Re-derive both sides' numbers here instead of trusting one side's payload.

        The naive value is computed in this class (see `_naive_join_value`); the
        row-level value comes from the metric's shared independent implementation,
        which is the same code the verifier uses - the adjudicator does not pretend
        to a fourth implementation.
        """
        if sub_question.metric not in self.BUILTIN_METRICS:
            # A declared metric has its own independent row walk; use it as the
            # adjudicator's grounding instead of trusting the challenge payload.
            definition = custom_metric(sub_question.metric)
            if definition is None:
                return None, None
            try:
                own = definition.independent(self.toolbox.dataset, **sub_question.filters)
                return None, float(own["value"])
            except Exception:  # noqa: BLE001 - a ruling must never crash
                return None, None
        dataset = self.toolbox.dataset
        filters = sub_question.filters
        try:
            naive = self._naive_join_value(dataset, sub_question.metric, filters)
            row = self._row_level_value(dataset, sub_question.metric, filters)
            return naive, row
        except Exception:  # noqa: BLE001 - a ruling must never crash; fall back to the artifact
            return None, None

    @staticmethod
    def _literal(value: str) -> str:
        return value.replace("'", "''")

    def _row_level_value(
        self, dataset: Dataset, metric: str, filters: dict[str, str]
    ) -> float:
        """The per-order total, computed by the adjudicator's own SQL.

        A different engine from the verifier's Python walk, with its own query text:
        it does not call the verifier's implementation.
        """
        if metric not in self.BUILTIN_METRICS:
            raise ValueError(f"no independent row-level method for metric {metric!r}")
        segment = filters.get("segment")
        clauses: list[str] = []
        if segment:
            clauses.append(f"o.segment = '{self._literal(segment)}'")
        if filters.get("start"):
            clauses.append(f"o.created_at >= '{self._literal(filters['start'])}'")
        if filters.get("end"):
            clauses.append(f"o.created_at <= '{self._literal(filters['end'])}'")
        if filters.get("status"):
            clauses.append(f"o.status = '{self._literal(filters['status'])}'")
        if filters.get("region"):
            clauses.append(f"o.region = '{self._literal(filters['region'])}'")
        clause = (" WHERE " + " AND ".join(clauses)) if clauses else ""

        if metric == "mrr":
            account_clause = ""
            if segment:
                account_clause += f" AND a.segment = '{self._literal(segment)}'"
            if filters.get("region"):
                account_clause += f" AND a.region = '{self._literal(filters['region'])}'"
            sql = (
                "WITH ranked AS (SELECT account_id, mrr, ROW_NUMBER() OVER ("
                "PARTITION BY account_id "
                "ORDER BY effective_at DESC, CAST(subscription_id AS TEXT) DESC"
                ") AS rn FROM subscriptions) "
                "SELECT COALESCE(SUM(r.mrr), 0) FROM ranked r "
                "JOIN accounts a ON a.account_id = r.account_id "
                f"WHERE r.rn = 1{account_clause}"
            )
        else:
            if metric == "refund_rate":
                base = (
                    "WITH per_order AS (SELECT o.order_id, "
                    "COALESCE(i.items, 0) AS items, COALESCE(rf.refunds, 0) AS refunds "
                    "FROM orders o "
                    "JOIN (SELECT order_id, SUM(qty * unit_price) AS items "
                    "FROM order_items GROUP BY order_id) i ON i.order_id = o.order_id "
                    "LEFT JOIN (SELECT order_id, SUM(amount) AS refunds "
                    "FROM refunds GROUP BY order_id) rf ON rf.order_id = o.order_id"
                    f"{clause}) "
                )
                sql = base + (
                    "SELECT COALESCE(ROUND(SUM(refunds) / NULLIF(SUM(items), 0) * 100.0, 2), 0) "
                    "FROM per_order"
                )
            else:
                base = (
                    "WITH per_order AS (SELECT o.order_id, "
                    "COALESCE(i.items, 0) - COALESCE(rf.refunds, 0) AS net "
                    "FROM orders o "
                    "JOIN (SELECT order_id, SUM(qty * unit_price) AS items "
                    "FROM order_items GROUP BY order_id) i ON i.order_id = o.order_id "
                    "LEFT JOIN (SELECT order_id, SUM(amount) AS refunds "
                    "FROM refunds GROUP BY order_id) rf ON rf.order_id = o.order_id"
                    f"{clause}) "
                )
                if metric == "order_count":
                    sql = base + "SELECT COUNT(*) FROM per_order"
                elif metric == "aov":
                    sql = base + (
                        "SELECT COALESCE(ROUND(SUM(net) / COUNT(*), 2), 0) FROM per_order"
                    )
                else:
                    sql = base + "SELECT COALESCE(ROUND(SUM(net), 2), 0) FROM per_order"
        sandbox = SQLSandbox(dataset)
        try:
            return float(sandbox.execute(sql).scalar() or 0.0)
        finally:
            sandbox.close()

    def _rule(self, proposal: Proposal, challenge: Challenge, sub_question: SubQuestion) -> Ruling:
        metric = sub_question.metric
        naive_own, row_own = self._own_numbers(sub_question)
        if metric == "mrr":
            return self._rule_mrr(proposal, challenge, naive_own, row_own, self.tolerance)
        if metric not in self.BUILTIN_METRICS and row_own is not None:
            if self.tolerance.within(proposal.value, row_own):
                return Ruling(culprit="none", actionable=False, critique="Consistent.")
            return Ruling(
                culprit="analyst",
                actionable=True,
                critique=(
                    f"Your value {proposal.value:,.2f} does not match the declared metric's "
                    f"independent row walk ({row_own:,.2f}). Re-derive the query from the "
                    "source rows according to the declared metric definition."
                ),
            )
        detail = challenge.detail
        row_value = row_own if row_own is not None else detail.get("value")
        naive_value = (
            naive_own
            if naive_own is not None
            else detail.get("naive_join_value", detail.get("naive_join_net_value"))
        )
        item_rows = int(detail.get("item_rows", 0))
        naive_rows = int(detail.get("naive_join_rows", 0))
        multi_refund = int(detail.get("orders_with_multiple_refunds", 0))

        proposal_matches_naive = (
            naive_value is not None
            and self.tolerance.within(proposal.value, float(naive_value))
        )
        challenge_matches_rows = (
            row_value is not None and self.tolerance.within(challenge.value, float(row_value))
        )
        if (
            proposal_matches_naive
            and challenge_matches_rows
            and not self.tolerance.within(proposal.value, challenge.value)
        ):
            worst = (detail.get("worst_orders") or [None])[0]
            example = (
                f" (e.g. {worst['order_id']}: {worst['item_rows']} item rows x "
                f"{worst['refund_rows']} refunds)"
                if worst
                else ""
            )
            if metric == "order_count":
                critique = (
                    f"Your count {proposal.value:,.0f} equals the joined row count "
                    f"({naive_rows:,}), not the number of orders "
                    f"({int(detail.get('orders_matched', 0))}){example}. The join multiplies "
                    "each order by its item rows and its refund rows. Count distinct order "
                    "ids, or pre-aggregate before joining."
                )
            elif metric == "aov":
                critique = (
                    f"Your average ${proposal.value:,.2f} divides the inflated revenue "
                    f"(${float(detail.get('naive_join_net_value', 0)):,.2f}) by the inflated "
                    f"row count ({naive_rows:,}). The honest figures are "
                    f"${float(detail.get('net_total', 0)):,.2f} over "
                    f"{int(detail.get('orders_matched', 0))} orders. Both numerator and "
                    "denominator are fan-out artifacts - aggregate per order first."
                )
            elif metric == "refund_rate":
                critique = (
                    f"Your refund rate {proposal.value:.2f}% matches the join-first value "
                    f"({naive_value:.2f}%). The join repeats each item row per refund and each "
                    f"refund per item row ({naive_rows:,} rows from {item_rows:,} item rows), "
                    "so both gross items and refunds are inflated. Pre-aggregate items and "
                    "refunds to one row per order, then divide total refunds by total gross "
                    "items before multiplying by 100."
                )
            else:
                critique = (
                    f"Your total ${proposal.value:,.2f} matches the naive join value exactly. "
                    f"The join produced {naive_rows:,} rows from {item_rows:,} item rows across "
                    f"{multi_refund} orders with multiple refunds{example}. Every refund "
                    "duplicates every item row of its order, so both the item sum and the "
                    "refund sum are inflated. Pre-aggregate order_items and refunds to one row "
                    "per order, then combine."
                )
            return Ruling(culprit="analyst", actionable=True, critique=critique)

        if challenge_matches_rows and not proposal_matches_naive:
            if metric == "refund_rate":
                detail_text = (
                    f"Your refund rate {proposal.value:.2f}% does not reconcile with the "
                    f"row-level rate {float(row_value or 0):.2f}%."
                )
            else:
                detail_text = (
                    f"Your total ${proposal.value:,.2f} does not reconcile with the row-level "
                    f"total ${float(row_value or 0):,.2f}."
                )
            return Ruling(
                culprit="analyst",
                actionable=True,
                critique=(
                    f"{detail_text} Re-derive from the raw rows before querying."
                ),
            )

        if proposal_matches_naive and not challenge_matches_rows:
            return Ruling(
                culprit="verifier",
                actionable=True,
                critique=(
                    "The verifier's total does not match its own row-level evidence. "
                    "Re-run the independent computation before challenging."
                ),
            )

        return Ruling(
            culprit="none",
            actionable=False,
            critique=(
                "Both artifacts are internally consistent and the evidence does not identify "
                "a culprit. Escalating to a human rather than guessing."
            ),
        )

    @staticmethod
    def _rule_mrr(
        proposal: Proposal,
        challenge: Challenge,
        naive_own: float | None = None,
        row_own: float | None = None,
        policy: TolerancePolicy | None = None,
    ) -> Ruling:
        tolerance = policy or DEFAULT_TOLERANCE
        detail = challenge.detail
        row_value = row_own if row_own is not None else float(detail.get("value", 0))
        naive_value = (
            naive_own if naive_own is not None else float(detail.get("naive_join_value", 0))
        )
        rows = int(detail.get("subscription_rows", 0))
        accounts = int(detail.get("accounts_matched", 0))
        multi = int(detail.get("accounts_with_multiple_rows", 0))
        worst = (detail.get("worst_accounts") or [None])[0]

        if (
            tolerance.within(proposal.value, naive_value)
            and tolerance.within(challenge.value, row_value)
            and multi
        ):
            example = (
                f" (e.g. {worst['account_id']}: {worst['rows']} rows, "
                f"${worst['all_rows_mrr']:,.2f} vs ${worst['latest_mrr']:,.2f} latest)"
                if worst
                else ""
            )
            return Ruling(
                culprit="analyst",
                actionable=True,
                critique=(
                    f"Your MRR ${proposal.value:,.2f} sums every subscription row: {rows} rows "
                    f"across {accounts} accounts, and {multi} accounts have more than one row"
                    f"{example}. Subscriptions is a history table and MRR is point-in-time - "
                    "take the latest row per account (ROW_NUMBER() OVER (PARTITION BY "
                    "account_id ORDER BY effective_at DESC)) and sum that."
                ),
            )
        if (
            tolerance.within(challenge.value, row_value)
            and not tolerance.within(proposal.value, naive_value)
        ):
            return Ruling(
                culprit="analyst",
                actionable=True,
                critique=(
                    f"Your MRR ${proposal.value:,.2f} does not reconcile with the latest-row "
                    f"total ${row_value:,.2f}. Re-derive per account before summing."
                ),
            )
        if (
            tolerance.within(proposal.value, naive_value)
            and not tolerance.within(challenge.value, row_value)
        ):
            return Ruling(
                culprit="verifier",
                actionable=True,
                critique="The verifier's total does not match its own per-account evidence.",
            )
        return Ruling(
            culprit="none",
            actionable=False,
            critique="No decisive evidence between the artifacts; escalating instead of guessing.",
        )
