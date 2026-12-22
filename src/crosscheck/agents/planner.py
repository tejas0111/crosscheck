"""Planner: turns a question into checkable sub-questions."""

from __future__ import annotations

from ..intent import check_supported, named_metrics, parse_filters, parse_intent
from ..llm.base import ModelError
from ..llm.prompts import planner_system, planner_user
from ..metrics import UnsupportedDataset, pack_for
from ..models import Plan, SubQuestion
from .base import Agent, AgentError


class Planner(Agent):
    role = "planner"

    def plan(self, question: str) -> Plan:
        if self.online:
            dataset = self.toolbox.dataset
            schema = ", ".join(
                f"{table}({', '.join(dataset.columns_for(table))})"
                for table in dataset.table_names
            )
            try:
                pack = pack_for(dataset.table_names)
            except UnsupportedDataset:
                pack = None
            try:
                return self._ask(
                    Plan,
                    planner_system(schema, pack.metrics if pack else ()),
                    planner_user(question),
                )
            except (ModelError, AgentError) as exc:
                if not self._can_fallback(exc):
                    raise

        # Offline policy: a transparent, rule-based decomposition. It is a policy, not a
        # model - the same Plan schema and the same downstream protocol are used either way.
        pack = pack_for(self.toolbox.dataset.table_names)
        named = named_metrics(question, pack.metrics)
        if len(named) > 1:
            # A compound question becomes one verified part per metric, never just
            # the first match that the parser happens to check.
            check_supported(question, pack.metrics)
            filters = parse_filters(question)
            if pack.name != "warehouse":
                filters.pop("start", None)
                filters.pop("end", None)
            return Plan(
                sub_questions=[
                    SubQuestion(
                        id=f"sq-{index + 1}",
                        question=question,
                        metric=metric,
                        filters=filters,
                    )
                    for index, metric in enumerate(named)
                ],
                success_criteria=(
                    "Every metric must be reproduced by a second, independent method "
                    "before any number is shown."
                ),
            )
        intent = parse_intent(question, pack.metrics)
        filters = intent.filters()
        if pack.name != "warehouse":
            filters.pop("start", None)
            filters.pop("end", None)
        return Plan(
            sub_questions=[
                SubQuestion(
                    id="sq-1",
                    question=question,
                    metric=intent.metric,
                    filters=filters,
                )
            ],
            success_criteria=(
                "The metric must be reproduced by a second, independent method "
                "before any number is shown."
            ),
        )
