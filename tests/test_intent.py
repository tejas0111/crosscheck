"""A question is either understood or refused - never silently reinterpreted."""

from __future__ import annotations

import pytest

from crosscheck.intent import UnsupportedQuestion, parse_intent


@pytest.mark.parametrize("period", ["Q3 2025", "Q3 2026", "on 2026-03-12", "from 2026-03-12"])
def test_full_width_digits_preserve_period(period):
    wide = period.translate(str.maketrans("0123456789", "０１２３４５６７８９"))
    assert parse_intent(f"order count {wide}").filters() == parse_intent(
        f"order count {period}"
    ).filters()


@pytest.mark.parametrize("period", [
    "between 2026-03-12", "after 9999-12-31", "before 0001-01-01",
    "since Q3 2026", "since 2026-03-12 and before 2026-04-01",
])
def test_invalid_or_ambiguous_date_bounds_are_refused(period):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(f"order count {period}")


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue last quarter?",
        "What was net revenue in the previous quarter?",
        "What was net revenue this month?",
        "What was net revenue year to date?",
        "What was net revenue month to date?",
    ],
)
def test_relative_dates_are_refused(question: str):
    """A relative period must not silently become 'all time'."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue",))


@pytest.mark.parametrize(
    ("question", "reference", "start", "end"),
    [
        ("What was net revenue last quarter?", "2026-12-31", "2026-07-01", "2026-09-30"),
        ("What was net revenue this quarter?", "2026-12-31", "2026-10-01", "2026-12-31"),
        ("What was net revenue this quarter?", "2026-05-10", "2026-04-01", "2026-06-30"),
        ("What was net revenue last month?", "2026-01-15", "2025-12-01", "2025-12-31"),
        ("What was net revenue last year?", "2026-05-10", "2025-01-01", "2025-12-31"),
    ],
)
def test_relative_periods_resolve_from_a_dataset_reference_date(
    question, reference, start, end
):
    """With an explicit dataset reference date, relative periods bind to ISO dates."""
    intent = parse_intent(question, ("revenue",), reference_date=reference)
    assert (intent.start, intent.end) == (start, end)


@pytest.mark.parametrize(
    ("question", "segment"),
    [
        ("What was net revenue for mid-market customers?", "midmarket"),
        ("What was net revenue for mid market customers?", "midmarket"),
        ("What was net revenue for small business customers?", "smb"),
        ("What was net revenue for enterprise customers?", "enterprise"),
    ],
)
def test_segment_spellings_are_understood(question: str, segment: str):
    """A segment the user named must not be dropped from the filters."""
    assert parse_intent(question, ("revenue",)).segment == segment


@pytest.mark.parametrize(
    ("question", "status"),
    [
        ("What was net revenue for completed orders?", "completed"),
        ("What was net revenue for cancelled orders?", "cancelled"),
        ("What was net revenue for canceled orders?", "cancelled"),
        ("What was net revenue for refunded orders?", "refunded"),
        ("What was net revenue?", None),
    ],
)
def test_order_status_is_parsed(question: str, status: str | None):
    assert parse_intent(question, ("revenue",)).status == status


def test_a_spelled_out_quarter_is_parsed():
    intent = parse_intent("What was net revenue in the third quarter?", ("revenue",))
    assert (intent.start, intent.end) == ("2026-07-01", "2026-09-30")


def test_a_bare_year_becomes_the_whole_year():
    intent = parse_intent("What was net revenue in 2025?", ("revenue",))
    assert (intent.start, intent.end) == ("2025-01-01", "2025-12-31")


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue for pending orders?",
        "What was net revenue for shipped orders?",
    ],
)
def test_a_named_dimension_that_cannot_be_filtered_is_refused(question: str):
    """Dropping a constraint the user stated answers a different question."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue",))


def test_a_metric_the_dataset_cannot_verify_is_not_substituted():
    """'net revenue' on the SaaS pack must not be answered (and stamped) as MRR."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent("What was net revenue?", ("mrr",))


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue in Q3 excluding refunds for enterprise customers?",
        "What was net revenue in Q3 for enterprise customers with more than 5 orders?",
        "What was net revenue in Q3 for our largest customers?",
        "What was net revenue for the top segment?",
    ],
)
def test_an_unhandled_qualifier_is_refused(question: str):
    """Ignoring a qualifier answers a different question, so refuse it."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


@pytest.mark.parametrize(
    "question",
    [
        "What was gross revenue in Q3?",
        "What was the profit margin in Q3?",
    ],
)
def test_a_revenue_qualifier_it_cannot_represent_is_refused(question: str):
    """'gross revenue' must not be answered - and stamped - as net revenue."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue",))


@pytest.mark.parametrize(
    "question",
    [
        "What was revenue in July?",
        "What was revenue in March?",
        "What was revenue in summer?",
        "What was revenue in Sep?",
    ],
)
def test_a_month_or_season_is_refused_not_dropped(question: str):
    """Only quarters, explicit dates and years are understood; say so otherwise."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue",))


@pytest.mark.parametrize(
    ("question", "region"),
    [
        ("What was net revenue in EMEA?", "EMEA"),
        ("What was net revenue for APAC customers?", "APAC"),
        ("What was net revenue in NA?", "NA"),
        ("What was net revenue?", None),
    ],
)
def test_a_region_is_parsed(question: str, region: str | None):
    assert parse_intent(question, ("revenue",)).region == region


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue in LATAM?",
        "What was net revenue in Europe?",
        "What was net revenue for USA customers?",
    ],
)
def test_a_region_it_cannot_filter_is_refused(question: str):
    """Only NA, EMEA and APAC exist as filters; another place must not be dropped."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue",))


def test_two_segments_are_refused():
    with pytest.raises(UnsupportedQuestion):
        parse_intent(
            "What was net revenue in Q3 for enterprise and SMB customers?",
            ("revenue", "order_count", "aov"),
        )


def test_two_quarters_are_refused():
    with pytest.raises(UnsupportedQuestion):
        parse_intent(
            "What was net revenue in Q3 2025 and Q4 2026 for enterprise customers?",
            ("revenue",),
        )


def test_an_explicit_range_across_years_is_still_supported():
    intent = parse_intent(
        "What was net revenue between 2025-12-01 and 2026-01-31?", ("revenue",)
    )
    assert (intent.start, intent.end) == ("2025-12-01", "2026-01-31")


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue in Atlantis?",
        "What was net revenue for Acme customers?",
        "What was net revenue in Q3 for our biggest client?",
    ],
)
def test_an_unknown_filter_value_is_refused(question: str):
    """A word in a filter position that the parser does not know must not be dropped."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue in Q3 for enterprise customers?",
        "How many orders were there in Q3 for enterprise customers?",
        "What was the average order value in Q3 for enterprise customers?",
        "What was MRR for enterprise accounts in EMEA?",
        "What was net revenue for completed orders in 2025?",
        "What was net revenue in the third quarter for mid-market customers?",
        "What was net revenue between 2025-12-01 and 2026-01-31?",
        "What was net revenue in Q3 2025 for small business customers?",
    ],
)
def test_supported_phrasings_still_parse(question: str):
    """Being strict must not turn ordinary supported questions into refusals."""
    intent = parse_intent(
        question, ("revenue", "order_count", "aov") if "MRR" not in question else ("mrr",)
    )
    assert intent.metric


@pytest.mark.parametrize(
    "question",
    [
        "July revenue",  # a month outside a filter position
        "Sep revenue",  # an abbreviated month, guarded by a separate pattern
        "LATAM revenue",  # a region outside a filter position
        "top customers revenue",  # a qualifier outside a filter position
    ],
)
def test_unhandled_words_are_refused_outside_filter_positions_too(question: str):
    """The general filter check only sees words after a preposition; these do not."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


@pytest.mark.parametrize(
    "question",
    [
        "What was revenue for customer O-1137?",
        "What was revenue for account A-42?",
        "What was revenue for product PRO-01?",
    ],
)
def test_an_entity_id_it_cannot_filter_is_refused(question: str):
    """Dropping the id would answer the global total as if it were the customer's."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


def test_quarters_and_years_are_not_mistaken_for_entity_ids():
    intent = parse_intent("What was net revenue in Q3 2025?", ("revenue",))
    assert (intent.start, intent.end) == ("2025-07-01", "2025-09-30")


@pytest.mark.parametrize(
    "question",
    [
        "Show me monthly revenue for 2026",
        "What was annual revenue in 2026?",
        "weekly revenue in Q3",
        "quarterly revenue in 2026",
        "daily revenue in July 2026",
    ],
)
def test_temporal_granularity_it_cannot_compute_is_refused(question):
    """'monthly revenue' must not be silently certified as an annual total."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


def test_monthly_recurring_revenue_is_still_mrr():
    intent = parse_intent("What was monthly recurring revenue?", ("mrr",))
    assert intent.metric == "mrr"


@pytest.mark.parametrize(
    "question,start,end",
    [
        (
            "What was net revenue for enterprise customers from 2026-07-01 to 2026-09-30?",
            "2026-07-01",
            "2026-09-30",
        ),
        ("What was net revenue between 2026-07-01 and 2026-09-30?", "2026-07-01", "2026-09-30"),
    ],
)
def test_explicit_iso_date_ranges_are_not_expanded_to_a_year(question, start, end):
    """'from X to Y' must never silently become a full-year total."""
    intent = parse_intent(question, ("revenue", "order_count", "aov"))
    assert (intent.start, intent.end) == (start, end)


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue from 2026-07-01 to 2026-09-30 and in Q1 2026?",
        "What was net revenue from 2026-09-30 to 2026-07-01?",
        "What was net revenue from 2026-07-01 to 2026-09-30 or 2025-01-01 to 2025-03-31?",
    ],
)
def test_conflicting_or_inverted_date_ranges_are_refused(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


@pytest.mark.parametrize(
    "question,metric",
    [
        ("How many orders were placed in Q3 2025?", "order_count"),
        ("How much net revenue did enterprise customers generate in Q3 2025?", "revenue"),
    ],
)
def test_common_verbs_are_understood_not_refused(question, metric):
    intent = parse_intent(question, ("revenue", "order_count", "aov"))
    assert intent.metric == metric


def test_how_much_did_we_sell_in_a_month_is_revenue():
    intent = parse_intent("How much did we sell in July 2026?", ("revenue", "order_count", "aov"))
    assert intent.metric == "revenue"
    assert (intent.start, intent.end) == ("2026-07-01", "2026-07-31")


@pytest.mark.parametrize(
    "question,start,end",
    [
        ("net revenue in July 2026", "2026-07-01", "2026-07-31"),
        ("What was net revenue in February 2025?", "2025-02-01", "2025-02-28"),
        ("net revenue in Jan 2026", "2026-01-01", "2026-01-31"),
        ("net revenue in Dec 2024 for enterprise customers", "2024-12-01", "2024-12-31"),
    ],
)
def test_an_explicit_month_and_year_is_a_checkable_period(question, start, end):
    """A precise calendar month is a filter, not an unsupported relative date."""
    intent = parse_intent(question, ("revenue", "order_count", "aov"))
    assert (intent.start, intent.end) == (start, end)


@pytest.mark.parametrize(
    "question",
    [
        "net revenue in July",  # no year: ambiguous
        "net revenue last July",  # relative date
        "net revenue in July 2025 and August 2025",  # two months
    ],
)
def test_a_month_without_one_unambiguous_year_is_still_refused(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


@pytest.mark.parametrize(
    "question",
    [
        "What was enterprize net revenue in Q3?",
        "What was net revenue for enterprise customers who churned?",
    ],
)
def test_a_content_word_it_cannot_place_is_refused(question: str):
    """Every content word must be consumed by the parser, or the question is refused."""
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count", "aov"))


@pytest.mark.parametrize(
    ("question", "start"),
    [
        ("How many orders were there on 2026-03-12?", "2026-03-12"),
        ("What was net revenue for 2026-03-12?", "2026-03-12"),
        ("How many orders were there from 2026-03-12 to 2026-03-14?", "2026-03-12"),
    ],
)
def test_an_explicit_iso_date_is_a_one_day_period(question, start):
    intent = parse_intent(question, ("revenue", "order_count"))
    assert intent.start == start
    if "from" in question:
        assert intent.end == "2026-03-14"
    else:
        assert intent.end == start


@pytest.mark.parametrize(
    "question",
    [
        "How many orders were there on 2026-03-12 and 2026-03-13?",
        "How many orders were there on 2026-02-30?",
        "How many orders were there on 2026-03-12 in Q3 2026?",
        "How many orders were there from 2026-03-14 to 2026-03-12?",
    ],
)
def test_ambiguous_or_invalid_dates_are_refused(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count"))


@pytest.mark.parametrize(
    "question",
    [
        "How many orders were there in Q3 2026 > $500?",
        "How many orders were there in Q3 2026 >= $500?",
        "How many orders were there in Q3 2026 < $500?",
        "How many orders were there in Q3 2026 with $500?",
        "How many orders were there in Q3 2026 above 500?",
        "How many orders were there in Q3 2026 with 500+ items?",
    ],
)
def test_numeric_thresholds_are_refused_not_dropped(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count"))


@pytest.mark.parametrize(
    "question",
    [
        "How many orders were there for customer 42?",
        "How many orders were there with 2 items?",
        "How many orders were there with total 500?",
        "How many orders were there in Q3 2026 for order 12345?",
        "What was net revenue in Q3 2026 at 15 percent?",
    ],
)
def test_numeric_values_and_identifiers_are_refused_not_dropped(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count"))


@pytest.mark.parametrize(
    "question",
    [
        "What was revenue in 2026 and 2025?",
        "What was revenue from 2025 to 2026?",
        "What was revenue in 2026 or 2025?",
        "How many orders were there through 2026-03-12?",
    ],
)
def test_multiple_years_and_through_dates_are_refused(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count"))


@pytest.mark.parametrize(
    ("question", "start", "end"),
    [
        ("What was net revenue in the previous year?", "2025-01-01", "2025-12-31"),
        ("What was net revenue in Q3 of last year?", "2025-07-01", "2025-09-30"),
        ("What was net revenue in Q3 of previous year?", "2025-07-01", "2025-09-30"),
        ("What was net revenue in March of last year?", "2025-03-01", "2025-03-31"),
        ("What was net revenue this year?", "2026-01-01", "2026-12-31"),
        ("What was net revenue in Q3 of this year?", "2026-07-01", "2026-09-30"),
    ],
)
def test_relative_years_resolve_and_combine_with_quarters_and_months(
    question, start, end
):
    intent = parse_intent(
        question, ("revenue",), default_year=2026, reference_date="2026-12-31"
    )
    assert (intent.start, intent.end) == (start, end)


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue in Q3 2025 last year?",
        "What was net revenue in Q3 last quarter?",
        "What was net revenue in March 2026 last year?",
        "What was net revenue on 2026-03-12 last year?",
    ],
)
def test_relative_periods_mixed_with_explicit_periods_are_refused(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(
            question, ("revenue",), default_year=2026, reference_date="2026-12-31"
        )


@pytest.mark.parametrize(
    "question",
    [
        "How many orders were there in Q3 for enterprise customers or customers in EMEA?",
        "How many orders were there in July 2026 or Q4?",
        "How many orders were there in July 2026 and Q4?",
        "What was net revenue in Q3 for enterprise customers or in EMEA?",
    ],
)
def test_disjunctions_and_mixed_month_quarter_periods_are_refused(question):
    with pytest.raises(UnsupportedQuestion):
        parse_intent(question, ("revenue", "order_count"))


def test_positive_single_month_and_single_quarter_still_parse():
    month = parse_intent("How many orders were there in July 2026?", ("order_count",))
    assert (month.start, month.end) == ("2026-07-01", "2026-07-31")
    quarter = parse_intent("How many orders were there in Q4 2026?", ("order_count",))
    assert (quarter.start, quarter.end) == ("2026-10-01", "2026-12-31")
    both = parse_intent(
        "How many orders were there in Q3 for enterprise customers in EMEA?",
        ("order_count",),
    )
    assert both.filters() == {
        "segment": "enterprise",
        "region": "EMEA",
        "start": "2026-07-01",
        "end": "2026-09-30",
    }
