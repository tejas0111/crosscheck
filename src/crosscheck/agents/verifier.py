"""Verifier: re-derives the number with a different method.

Offline policy: the row-level recomputation in `tools/recompute.py` (pure Python,
grouped per order, no joins). It is structurally different from the analyst's SQL.
When a model is configured it may write the explanation, but the number is always
taken from the artifact - a model can never move the verified value.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..llm.prompts import verifier_system, verifier_user
from ..models import Challenge, Proposal, SubQuestion
from ..protocol import TOLERANCE
from .base import Agent


@dataclass
class Challenged:
    challenge: Challenge
    evidence: dict[str, Any] = field(default_factory=dict)


class Verifier(Agent):
    role = "verifier"

    def challenge(self, sub_question: SubQuestion, proposal: Proposal) -> Challenged:
        filters = sub_question.filters
        evidence = self.toolbox.recompute(
            segment=filters.get("segment"),
            start=filters.get("start"),
            end=filters.get("end"),
        )
        independent = float(evidence["value"])
        agrees = abs(independent - proposal.value) <= TOLERANCE
        delta = round(independent - proposal.value, 2)
        if agrees:
            reasoning = (
                f"Independent row-level recompute gives ${independent:,.2f}; "
                f"the analyst's ${proposal.value:,.2f} agrees within ${TOLERANCE:.2f}."
            )
        else:
            reasoning = (
                f"Independent row-level recompute gives ${independent:,.2f} but the analyst "
                f"claims ${proposal.value:,.2f} (delta ${delta:,.2f}). Evidence: "
                f"{evidence['orders_matched']} orders, {evidence['item_rows']} item rows, "
                f"{evidence['refund_rows']} refund rows; the naive join would have produced "
                f"{evidence['naive_join_rows']:,} rows."
            )

        if self.online:
            model_output = self._ask(
                Challenge,
                verifier_system(),
                verifier_user(sub_question.question, proposal, evidence),
            )
            # Ground the model's prose in the artifact: the numbers are not its to change.
            challenge = model_output.model_copy(
                update={
                    "agrees": agrees,
                    "value": independent,
                    "method": "recompute",
                    "detail": evidence,
                }
            )
        else:
            challenge = Challenge(
                agrees=agrees,
                value=independent,
                reasoning=reasoning,
                detail=evidence,
            )
        return Challenged(challenge=challenge, evidence=evidence)
