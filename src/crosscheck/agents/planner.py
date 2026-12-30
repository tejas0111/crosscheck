"""Planner: turns a question into checkable sub-questions."""

from __future__ import annotations

import calendar
import re

from ..dataset import REGIONS, SEGMENTS
from ..intent import (
    QUARTERS,
    UnsupportedQuestion,
    check_supported,
    dataset_reference_date,
    dataset_years,
    named_metrics,
    normalize_question,
    parse_filters,
    parse_intent,
    shared_metric_filters,
)
from ..llm.base import ModelError
from ..llm.prompts import planner_system, planner_user
from ..metrics import MetricPack, UnsupportedDataset, pack_for
from ..models import Plan, SubQuestion
from .base import Agent, AgentError


def is_comparison_question(question: str) -> bool:
    return bool(
        re.search(r"\b(?:compare|change|grow|increase|rise)\b", question, re.IGNORECASE)
    )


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


def _parse_if_possible(
    question: str, pack: MetricPack, default_year: int | None, reference_date: str | None
):
    """Parse a model-written sub-question when it carries enough detail to check."""
    try:
        return parse_intent(question, pack.metrics, default_year, reference_date)
    except UnsupportedQuestion:
        return None


class Planner(Agent):
    role = "planner"

    def _comparison_plan(self, question: str) -> Plan:
        text = " ".join(normalize_question(question).strip().rstrip("?.").split())
        q = r"(?P<qa>Q[1-4])(?: (?P<ya>20\d\d))?"
        q2 = r"(?P<qb>Q[1-4])(?: (?P<yb>20\d\d))?"
        suffix = r"(?P<suffix> (?:for|in|with) .+)?"
        patterns = [
            rf"Compare (?P<phrase>.+?) (?:in|between) {q} and {q2}{suffix}",
            (
                r"Compare (?P<qa>Q[1-4])(?: (?P<ya>20\d\d))? and "
                r"(?P<qb>Q[1-4])(?: (?P<yb>20\d\d))? (?P<phrase>.+)"
            ),
            (
                rf"How (?:much )?did (?P<phrase>.+?) "
                rf"(?:change|grow|increase|rise) from {q} to {q2}{suffix}"
            ),
            rf"What (?:was|is) the change in (?P<phrase>.+?) from {q} to {q2}{suffix}",
        ]
        if text.lower().startswith("compare "):
            patterns = patterns[:2]
        matched = None
        for pattern in patterns:
            matched = re.fullmatch(pattern, text, re.IGNORECASE)
            if matched is not None:
                break
        if matched is None:
            return self._entity_comparison_plan(text)
        groups = matched.groupdict()
        phrase = groups["phrase"]
        qa, ya = groups["qa"], groups.get("ya")
        qb, yb = groups["qb"], groups.get("yb")
        suffix = groups.get("suffix") or ""
        dataset = self.toolbox.dataset
        pack = pack_for(dataset.table_names)
        named = named_metrics(text, pack.metrics)
        if len(named) != 1 or named_metrics(phrase, pack.metrics) != named:
            raise UnsupportedQuestion("A comparison must name exactly one metric.")
        year = _default_year(dataset)
        shared = parse_intent(phrase + suffix, pack.metrics, year).filters()
        if "start" in shared:
            raise UnsupportedQuestion("A comparison cannot include an additional period.")
        parts = []
        labels = []
        for index, (q, explicit) in enumerate(((qa, ya), (qb, yb)), 1):
            resolved = explicit or year
            if not resolved:
                raise UnsupportedQuestion("Name the year for each quarter, e.g. Q2 2026.")
            label = f"{q.upper()} {resolved}"
            labels.append(label)
            start, end = QUARTERS[q.lower()]
            filters = {**shared, "start": f"{resolved}-{start}", "end": f"{resolved}-{end}"}
            _check_point_in_time(filters, pack.name)
            parts.append(SubQuestion(
                id=f"sq-{index}", question=f"What was {phrase} in {label}{suffix}?",
                metric=named[0], filters=filters,
            ))
        if labels[0] == labels[1]:
            raise UnsupportedQuestion("Name two distinct quarters to compare.")
        return Plan(
            sub_questions=parts,
            success_criteria=(
                "Verify both periods independently before publishing the change. "
                f"[compare periods={labels[0]}->{labels[1]}]"
            ),
        )

    def _entity_comparison_plan(self, text: str) -> Plan:
        """Decompose a comparison of two segment values in one quarter."""
        pair = re.fullmatch(
            r"Compare (.+?) (?:(?:for|between) )?(\w+) (?:and|vs) (\w+) "
            r"in (Q[1-4])(?: (20\d\d))?( (?:for|in|with) .+)?",
            text, re.IGNORECASE,
        )
        if pair is None:
            raise UnsupportedQuestion(
                "Compare one metric across two quarters or two segments in one quarter."
            )
        phrase, first, second, quarter, explicit, suffix = pair.groups()
        suffix = suffix or ""
        first, second = first.lower(), second.lower()
        if first == second or first not in SEGMENTS or second not in SEGMENTS:
            raise UnsupportedQuestion(f"Name two distinct segments: {', '.join(SEGMENTS)}.")
        dataset = self.toolbox.dataset
        pack = pack_for(dataset.table_names)
        named = named_metrics(text, pack.metrics)
        if len(named) != 1 or named_metrics(phrase, pack.metrics) != named:
            raise UnsupportedQuestion("An entity comparison must name exactly one metric.")
        year = _default_year(dataset)
        shared = parse_intent(phrase + suffix, pack.metrics, year).filters()
        if "segment" in shared or "start" in shared:
            raise UnsupportedQuestion("A comparison cannot include another segment or period.")
        resolved = explicit or year
        if not resolved:
            raise UnsupportedQuestion("Name the year for the quarter, e.g. Q3 2026.")
        label = f"{quarter.upper()} {resolved}"
        start, end = QUARTERS[quarter.lower()]
        shared.update(start=f"{resolved}-{start}", end=f"{resolved}-{end}")
        _check_point_in_time(shared, pack.name)
        parts = [
            SubQuestion(
                id=f"sq-{index}",
                question=f"What was {phrase} in {label}{suffix} for {value} customers?",
                metric=named[0],
                filters={**shared, "segment": value},
            )
            for index, value in enumerate((first, second), 1)
        ]
        return Plan(
            sub_questions=parts,
            success_criteria=(
                "Verify both entities independently before publishing the change. "
                f"[compare entities={first}->{second}]"
            ),
        )

    def _grouped_plan(self, question: str) -> Plan | None:
        """Decompose 'by segment/region' or 'which ... highest/lowest' into parts."""
        lowered = question.lower()
        dim = r"(segment|region|status)"
        grouped = re.search(rf"\b(?:by|per|for each)\s+{dim}\b", lowered)
        rank = re.search(
            rf"\b(?:which|what)\s+{dim}\s+had\s+the\s+"
            r"(?:highest|lowest|most|least|largest|smallest|top|bottom)\b"
            rf"|\b(?:top|bottom)\s+{dim}\b",
            lowered,
        )
        first = grouped or rank
        if first is None:
            return None
        dimension = first.group(1)
        direction = (
            "lowest"
            if rank
            and any(
                word in rank.group(0).lower()
                for word in ("lowest", "least", "smallest", "bottom")
            )
            else "highest"
        )
        pack = pack_for(self.toolbox.dataset.table_names)
        default_year = _default_year(self.toolbox.dataset)
        reference_date = dataset_reference_date(self.toolbox.dataset)
        if grouped:
            stripped = question[: grouped.start()] + question[grouped.end() :]
        else:
            assert rank is not None
            stripped = question[: rank.start()] + " " + question[rank.end() :]
            stripped = stripped.strip().lstrip("?,;:").strip()
        check_supported(stripped, pack.metrics, allow_relative=reference_date is not None)
        named = named_metrics(question, pack.metrics)
        if len(named) != 1:
            raise UnsupportedQuestion(
                "A grouped question must name exactly one metric: "
                f"{', '.join(pack.metrics)}."
            )
        filters = parse_filters(stripped, default_year, reference_date)
        if dimension in filters:
            raise UnsupportedQuestion(
                f"This question both filters and groups by {dimension}; "
                "I verify one claim at a time."
            )
        if pack.name == "saas" and dimension == "status":
            raise UnsupportedQuestion(
                "MRR is point in time: I cannot group it by order status."
            )
        _check_point_in_time(filters, pack.name)
        dataset = self.toolbox.dataset
        if pack.name == "warehouse":
            table = "orders"
        elif pack.name == "saas":
            table = "accounts"
        else:
            tables = dataset.table_names
            preferred = sorted(tables, key=lambda name: name not in pack.requires)
            table = next(
                (
                    name
                    for name in preferred
                    if dimension in dataset.columns_for(name)
                ),
                tables[0],
            )
        if dimension not in dataset.columns_for(table):
            raise UnsupportedQuestion(
                f"I cannot group this dataset by {dimension}: the {table} table has "
                f"no {dimension} column."
            )
        present = {
            str(row.get(dimension))
            for row in dataset.table(table)
            if row.get(dimension)
        }
        if not present:
            raise UnsupportedQuestion(
                f"No {dimension} values exist in this dataset to group by."
            )
        known_domain = (
            SEGMENTS if dimension == "segment"
            else REGIONS if dimension == "region"
            else ("completed", "cancelled", "refunded")
        )
        values = [value for value in known_domain if value in present]
        values += sorted(present - set(values))
        base = stripped.strip().rstrip("?")
        lead = (
            "for"
            if dimension in {"segment", "region"}
            else "with status"
        )
        suffix = "customers" if dimension == "segment" else ""
        return Plan(
            sub_questions=[
                SubQuestion(
                    id=f"sq-{index + 1}",
                    question=f"{base} {lead} {value} {suffix}?".replace("  ", " ").strip(),
                    metric=named[0],
                    filters={**filters, dimension: value},
                )
                for index, value in enumerate(values)
            ],
            success_criteria=(
                f"Every {dimension} must be reproduced by a second, independent "
                f"method. The {dimension}s partition the orders, so their verified "
                "sum is the unfiltered total by construction."
                + (f" [rank={direction}, dimension={dimension}]" if rank else "")
            ),
        )

    def _monthly_plan(self, question: str) -> Plan | None:
        """Decompose 'by month in YYYY' into 12 self-contained verified months."""
        frequency = r"\b(?:monthly(?!\s+recurring)|month\s+by\s+month|(?:by|per)\s+month)\b"
        if not re.search(frequency, question, re.IGNORECASE):
            return None
        years = set(re.findall(r"\b(20\d\d)\b", question))
        if len(years) != 1:
            raise UnsupportedQuestion(
                "A by-month question must name exactly one year (e.g. 'by month in 2026')."
            )
        year = next(iter(years))
        pack = pack_for(self.toolbox.dataset.table_names)
        stripped = re.sub(rf"{frequency}|\b(?:trend|show)\b", " ", question, flags=re.IGNORECASE)
        check_supported(
            stripped, pack.metrics,
            allow_relative=dataset_reference_date(self.toolbox.dataset) is not None,
        )
        named = named_metrics(stripped, pack.metrics)
        if len(named) != 1:
            raise UnsupportedQuestion(
                "A by-month question must name exactly one metric: "
                f"{', '.join(pack.metrics)}."
            )
        filters = parse_filters(stripped, None)
        _check_point_in_time(filters, pack.name)
        if filters.get("start") != f"{year}-01-01" or filters.get("end") != f"{year}-12-31":
            raise UnsupportedQuestion("A by-month question must cover one full calendar year.")
        metric_phrase = named[0].replace("_", " ")
        suffix = ""
        if "segment" in filters:
            suffix += f" for {filters['segment']} customers"
        if "region" in filters:
            suffix += f" in {filters['region']}"
        if "status" in filters:
            suffix += f" with status {filters['status']}"
        sub_questions = []
        for month in range(1, 13):
            start = f"{year}-{month:02d}-01"
            end = f"{year}-{month:02d}-{calendar.monthrange(int(year), month)[1]:02d}"
            sub_questions.append(
                SubQuestion(
                    id=f"sq-{month}",
                    question=f"What was {metric_phrase} in {calendar.month_name[month]} {year}"
                    f"{suffix}?",
                    metric=named[0],
                    filters={**filters, "start": start, "end": end},
                )
            )
        return Plan(
            sub_questions=sub_questions,
            success_criteria=(
                "Every month must be reproduced by a second, independent method. "
                "The 12 months partition the year, so their verified sum is the "
                f"annual total by construction. [series months={year}]"
            ),
        )

    def plan(self, question: str) -> Plan:
        question = normalize_question(question)
        if is_comparison_question(question):
            return self._comparison_plan(question)
        # Grouped decomposition is a protocol property, not an offline-only feature:
        # online mode must support the same questions without a regression.
        grouped_plan = self._grouped_plan(question)
        if grouped_plan is not None:
            return grouped_plan
        monthly_plan = self._monthly_plan(question)
        if monthly_plan is not None:
            return monthly_plan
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
                default_year = _default_year(dataset)
                reference_date = dataset_reference_date(dataset)
                from ..metrics import metric_catalog_entry

                catalog = [metric_catalog_entry(name) for name in pack.metrics]
                plan = self._ask(
                    Plan,
                    planner_system(
                        schema, pack.metrics, default_year, reference_date, catalog
                    ),
                    planner_user(question),
                )
                # A model's plan gets no more authority than the offline parser:
                # the question must be supported, and every filter/metric must be
                # derived from the question text, not invented by the model.
                check_supported(question, pack.metrics, allow_relative=reference_date is not None)
                expected = parse_intent(question, pack.metrics, default_year, reference_date)
                want_filters = expected.filters()
                for sq in plan.sub_questions:
                    check_supported(
                        sq.question, pack.metrics, allow_relative=reference_date is not None
                    )
                    parsed = _parse_if_possible(sq.question, pack, default_year, reference_date)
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
        reference_date = dataset_reference_date(self.toolbox.dataset)
        allow_relative = reference_date is not None
        named = named_metrics(question, pack.metrics)
        if len(named) > 1:
            # A compound question becomes one verified part per metric, never just
            # the first match that the parser happens to check.
            check_supported(question, pack.metrics, allow_relative=allow_relative)
            filters = shared_metric_filters(question, named, default_year, reference_date)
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
        intent = parse_intent(question, pack.metrics, default_year, reference_date)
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
