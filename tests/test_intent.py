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
