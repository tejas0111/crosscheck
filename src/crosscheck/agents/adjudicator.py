"""Adjudicator: decides which side is at fault when methods disagree.

Offline policy: rules over the artifacts only - it compares the analyst's number with
the value a naive join would have produced and the verifier's number with the row-level
total. If the evidence is not decisive it refuses to guess and the run escalates.
"""

from __future__ import annotations

from ..llm.base import ModelError
from ..llm.prompts import adjudicator_system, adjudicator_user
from ..models import Challenge, Proposal, Ruling, SubQuestion
from ..protocol import TOLERANCE
from ..tools.sql import SQLResult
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
                return self._ground(model_ruling, proposal, challenge, sub_question.metric)
            except (ModelError, AgentError) as exc:
                if not self._can_fallback(exc):
                    raise
        return self._rule(proposal, challenge, sub_question.metric)

    def _ground(
        self, ruling: Ruling, proposal: Proposal, challenge: Challenge, metric: str
    ) -> Ruling:
        """Cross-check a model's ruling against the numbers before it can drive a retry."""
        reference = self._rule(proposal, challenge, metric)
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
    def _rule(proposal: Proposal, challenge: Challenge, metric: str = "revenue") -> Ruling:
        if metric == "mrr":
            return Adjudicator._rule_mrr(proposal, challenge)
        detail = challenge.detail
        row_value = detail.get("value")
        naive_value = detail.get("naive_join_value", detail.get("naive_join_net_value"))
        item_rows = int(detail.get("item_rows", 0))
        naive_rows = int(detail.get("naive_join_rows", 0))
        multi_refund = int(detail.get("orders_with_multiple_refunds", 0))

        proposal_matches_naive = (
            naive_value is not None and abs(proposal.value - float(naive_value)) <= TOLERANCE
        )
        challenge_matches_rows = (
            row_value is not None and abs(challenge.value - float(row_value)) <= TOLERANCE
        )
        if (
            proposal_matches_naive
            and challenge_matches_rows
            and abs(proposal.value - challenge.value) > TOLERANCE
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
            return Ruling(
                culprit="analyst",
                actionable=True,
                critique=(
                    f"Your total ${proposal.value:,.2f} does not reconcile with the row-level "
                    f"total ${float(row_value or 0):,.2f}. "
                    "Re-derive from the raw rows before querying."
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
    def _rule_mrr(proposal: Proposal, challenge: Challenge) -> Ruling:
        detail = challenge.detail
        row_value = float(detail.get("value", 0))
        naive_value = float(detail.get("naive_join_value", 0))
        rows = int(detail.get("subscription_rows", 0))
        accounts = int(detail.get("accounts_matched", 0))
        multi = int(detail.get("accounts_with_multiple_rows", 0))
        worst = (detail.get("worst_accounts") or [None])[0]

        if (
            abs(proposal.value - naive_value) <= TOLERANCE
            and abs(challenge.value - row_value) <= TOLERANCE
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
            abs(challenge.value - row_value) <= TOLERANCE
            and abs(proposal.value - naive_value) > TOLERANCE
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
            abs(proposal.value - naive_value) <= TOLERANCE
            and abs(challenge.value - row_value) > TOLERANCE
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
