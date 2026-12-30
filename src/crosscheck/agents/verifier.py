"""Verifier: re-derives the number with a different method.

Offline policy: the row-level recomputation in `tools/recompute.py` (pure Python,
grouped per order, no joins). It is structurally different from the analyst's SQL.
When a model is configured it may write the explanation, but the number is always
taken from the artifact - a model can never move the verified value.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..llm.base import ModelError
from ..llm.prompts import verifier_system, verifier_user
from ..metrics import custom_metric
from ..models import Challenge, Proposal, SubQuestion
from .base import Agent, AgentError


@dataclass
class Challenged:
    challenge: Challenge
    evidence: dict[str, Any] = field(default_factory=dict)


class Verifier(Agent):
    role = "verifier"

    def challenge(self, sub_question: SubQuestion, proposal: Proposal) -> Challenged:
        filters = sub_question.filters
        evidence = self.toolbox.recompute(
            metric=sub_question.metric,
            segment=filters.get("segment"),
            start=filters.get("start"),
            end=filters.get("end"),
            status=filters.get("status"),
            region=filters.get("region"),
        )
        from ..tools.recompute import format_value

        metric = sub_question.metric
        independent = float(evidence["value"])
        agrees = self.tolerance.within(independent, proposal.value)
        delta = round(independent - proposal.value, 2)
        custom = custom_metric(metric)
        if custom is not None:
            evidence_text = (
                custom.summary(evidence)
                if custom.summary is not None
                else f"independent value {format_value(metric, independent)}"
            )
        elif metric == "mrr":
            evidence_text = (
                f"{evidence['accounts_matched']} accounts, {evidence['subscription_rows']} "
                f"subscription rows ({evidence['accounts_with_multiple_rows']} accounts with "
                f"more than one); summing every row gives "
                f"{format_value(metric, evidence['naive_join_value'])}."
            )
        else:
            evidence_text = (
                f"{evidence['orders_matched']} orders, {evidence['item_rows']} item rows, "
                f"{evidence['refund_rows']} refund rows; the naive join would have produced "
                f"{evidence['naive_join_rows']:,} rows."
            )
            if evidence.get("refunds_without_items"):
                evidence_text += (
                    f" {evidence['refunds_without_items']} refund row(s) had no matching "
                    "items and were ignored by both methods."
                )
        if agrees:
            if self.tolerance.rel_tolerance_bps:
                tolerance_text = (
                    f"{self.tolerance.abs_tolerance!r} absolute or "
                    f"{self.tolerance.rel_tolerance_bps!r} bps relative"
                )
            else:
                tolerance_text = f"{self.tolerance.abs_tolerance!r}"
            reasoning = (
                f"Independent row-level recompute gives {format_value(metric, independent)}; "
                f"the analyst's {format_value(metric, proposal.value)} agrees within "
                f"{tolerance_text}. Evidence: {evidence_text}"
            )
        else:
            reasoning = (
                f"Independent row-level recompute gives {format_value(metric, independent)} but "
                f"the analyst claims {format_value(metric, proposal.value)} "
                f"(delta {format_value(metric, delta)}). Evidence: {evidence_text}"
            )

        if self.online:
            try:
                model_output = self._ask(
                    Challenge,
                    verifier_system(),
                    verifier_user(sub_question.question, proposal, evidence),
                )
            except (ModelError, AgentError) as exc:
                if not self._can_fallback(exc):
                    raise
                model_output = None
            model_derivation: dict[str, Any] = {}
            if model_output is not None and model_output.model_derivation.get("sql"):
                # The model may propose an executable second derivation; it runs under
                # the same read-only sandbox/guards and is sealed in the receipt, never
                # allowed to replace the artifact-bound recompute value.
                sql = str(model_output.model_derivation["sql"])
                try:
                    proposed = self.toolbox.run_sql(sql)
                    derived = float(proposed.scalar() or 0.0)
                    model_derivation = {
                        "sql": sql,
                        "value": derived,
                        "agrees_with_recompute": self.tolerance.within(derived, independent),
                        "agrees_with_analyst": self.tolerance.within(derived, proposal.value),
                    }
                except Exception as exc:  # noqa: BLE001 - failed derivation is evidence
                    model_derivation = {
                        "sql": sql,
                        "error": f"{type(exc).__name__}: {exc}"[:300],
                    }
            # Ground the model's prose in the artifact: the numbers are not its to change.
            challenge = (
                model_output.model_copy(
                    update={
                        "agrees": agrees,
                        "value": independent,
                        "method": str(evidence.get("method", "recompute")),
                        "detail": evidence,
                    }
                )
                if model_output is not None
                else Challenge(
                    agrees=agrees, value=independent, reasoning=reasoning, detail=evidence
                )
            ).model_copy(update={"model_derivation": model_derivation})
        else:
            challenge = Challenge(
                agrees=agrees,
                value=independent,
                reasoning=reasoning,
                detail=evidence,
            )
        return Challenged(challenge=challenge, evidence=evidence)
