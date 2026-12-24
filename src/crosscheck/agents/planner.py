"""Planner: turns a question into checkable sub-questions."""

from __future__ import annotations

import re

from ..dataset import SEGMENTS
from ..intent import (
    UnsupportedQuestion,
    check_supported,
    dataset_years,
    named_metrics,
    parse_filters,
    parse_intent,
)
from ..llm.base import ModelError
from ..llm.prompts import planner_system, planner_user
from ..metrics import MetricPack, UnsupportedDataset, pack_for
from ..models import Plan, SubQuestion
from .base import Agent, AgentError


def _check_point_in_time(filters: dict[str, str], pack_name: str) -> None:
    """MRR is point in time: a period or order status would be dropped, so refuse."""
    if pack_name == "saas" and {"start", "end", "status"} & set(filters):
        raise UnsupportedQuestion(
            "MRR is point in time: I can filter it by segment or region, not by a "
            "period or order status."
        )


def _default_year(dataset) -> int | None:
    """A bare quarter means the data's only year; with several, it is ambiguous."""
    years = dataset_years(dataset)
    return next(iter(years)) if len(years) == 1 else None


def _parse_if_possible(question: str, pack: MetricPack, default_year: int | None):
    """Parse a model-written sub-question when it carries enough detail to check."""
    try:
        return parse_intent(question, pack.metrics, default_year)
    except UnsupportedQuestion:
        return None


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
                if pack is None:
                    raise UnsupportedDataset("no metric pack supports this dataset")
                plan = self._ask(
                    Plan,
                    planner_system(schema, pack.metrics),
                    planner_user(question),
                )
                # A model's plan gets no more authority than the offline parser:
                # the question must be supported, and every filter/metric must be
                # derived from the question text, not invented by the model.
                default_year = _default_year(dataset)
                check_supported(question, pack.metrics)
                expected = parse_intent(question, pack.metrics, default_year)
                want_filters = expected.filters()
                for sq in plan.sub_questions:
                    check_supported(sq.question, pack.metrics)
                    parsed = _parse_if_possible(sq.question, pack, default_year)
                    if parsed is not None and (
                        parsed.metric != expected.metric
                        or parsed.filters() != want_filters
                    ):
                        raise UnsupportedQuestion(
                            "The plan does not match the question asked; I will not "
                            "certify an answer to a different question."
                        )
                    _check_point_in_time(sq.filters, pack.name)
                    if sq.metric != expected.metric or sq.filters != want_filters:
                        raise UnsupportedQuestion(
                            "The plan's metric or filters differ from the question "
                            "asked; I will not certify an answer to a different question."
                        )
                return plan
            except (ModelError, AgentError, UnsupportedQuestion, UnsupportedDataset) as exc:
                if not self._can_fallback(exc):
                    raise

        # Offline policy: a transparent, rule-based decomposition. It is a policy, not a
        # model - the same Plan schema and the same downstream protocol are used either way.
        pack = pack_for(self.toolbox.dataset.table_names)
        default_year = _default_year(self.toolbox.dataset)
        # "by segment" is answerable as one verified run per segment - the parts
        # reconcile to the total because each is the same metric with one filter.
        grouped = re.search(r"\b(?:by|per|for each)\s+segment\b", question.lower())
        if grouped:
            stripped = question[: grouped.start()] + question[grouped.end() :]
            check_supported(stripped, pack.metrics)
            named = named_metrics(question, pack.metrics)
            if len(named) != 1:
                raise UnsupportedQuestion(
                    "A grouped question must name exactly one metric: "
                    f"{', '.join(pack.metrics)}."
                )
            filters = parse_filters(stripped, default_year)
            _check_point_in_time(filters, pack.name)
            table = "orders" if pack.name == "warehouse" else "accounts"
            present = {
                str(row.get("segment"))
                for row in self.toolbox.dataset.table(table)
                if row.get("segment")
            }
            segments = [s for s in SEGMENTS if s in present] or list(SEGMENTS)
            # Each part gets a self-contained question naming its segment, so its
            # receipt's question binding verifies independently of the grouped ask.
            base = stripped.strip().rstrip("?")
            return Plan(
                sub_questions=[
                    SubQuestion(
                        id=f"sq-{index + 1}",
                        question=f"{base} for {segment} customers?",
                        metric=named[0],
                        filters={**filters, "segment": segment},
                    )
                    for index, segment in enumerate(segments)
                ],
                success_criteria=(
                    "Every segment must be reproduced by a second, independent "
                    "method. The segments partition the orders, so their verified "
                    "sum is the unfiltered total by construction."
                ),
            )
        named = named_metrics(question, pack.metrics)
        if len(named) > 1:
            # A compound question becomes one verified part per metric, never just
            # the first match that the parser happens to check.
            check_supported(question, pack.metrics)
            filters = parse_filters(question, default_year)
            _check_point_in_time(filters, pack.name)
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
        intent = parse_intent(question, pack.metrics, default_year)
        filters = intent.filters()
        _check_point_in_time(filters, pack.name)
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
