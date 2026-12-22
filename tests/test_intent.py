"""A question is either understood or refused - never silently reinterpreted."""

from __future__ import annotations

import pytest

from crosscheck.intent import UnsupportedQuestion, parse_intent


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
        "What was net revenue in EMEA?",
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
