"""Planner: turns a question into checkable sub-questions."""

from __future__ import annotations

from ..intent import parse_intent
from ..llm.base import ModelError
from ..llm.prompts import planner_system, planner_user
from ..models import Plan, SubQuestion
from .base import Agent, AgentError


class Planner(Agent):
    role = "planner"

    def plan(self, question: str) -> Plan:
        if self.online:
            try:
                return self._ask(Plan, planner_system(), planner_user(question))
            except (ModelError, AgentError) as exc:
                if not self._can_fallback(exc):
                    raise

        # Offline policy: a transparent, rule-based decomposition. It is a policy, not a
        # model - the same Plan schema and the same downstream protocol are used either way.
        intent = parse_intent(question)
        return Plan(
            sub_questions=[
                SubQuestion(
                    id="sq-1",
                    question=question,
                    metric=intent.metric,
                    filters=intent.filters(),
                )
            ],
            success_criteria=(
                "The metric must be reproduced by a second, independent method "
                "before any number is shown."
            ),
        )
