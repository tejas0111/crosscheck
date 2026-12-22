"""Disputes become training data - with provenance and a verified correction."""

from __future__ import annotations

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore
from crosscheck.training import dispute_example

QUESTION = "What was net revenue in Q3 for enterprise customers?"


@pytest.fixture(scope="module")
def example():
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(QUESTION, demo_dataset(), pace_ms=0)
    return dispute_example(outcome.run_id, QUESTION, events.read(outcome.run_id))


def test_example_is_labelled_and_verified(example):
    assert example is not None
    assert example["task"] == "verify_numeric_claim"
    assert example["question"] == QUESTION
    assert example["culprit"] == "analyst"
    assert example["verified"] is True


def test_example_contains_the_wrong_and_the_right_numbers(example):
    assert example["wrong_claim"]["value"] == pytest.approx(115722.63, abs=0.01)
    assert example["wrong_claim"]["method"] == "sql"
    assert example["independent_value"] == pytest.approx(97653.58, abs=0.01)
    assert example["independent_method"] == "recompute"
    assert example["corrected_claim"]["value"] == pytest.approx(97653.58, abs=0.01)
    assert "Pre-aggregate" in example["critique"]


def test_example_carries_the_evidence(example):
    assert example["evidence"]["naive_join_rows"] > example["evidence"]["item_rows"]
    assert example["evidence"]["orders_with_multiple_refunds"] > 0


def test_example_has_provenance_hashes(example):
    hashes = example["provenance"]["event_hashes"]
    assert set(hashes) == {"wrong_claim", "challenge", "ruling", "verdict"}
    assert all(len(value) == 64 for value in hashes.values())
    assert example["provenance"]["run_id"]


def test_a_run_without_a_dispute_produces_nothing():
    assert dispute_example("run_x", "q", []) is None
