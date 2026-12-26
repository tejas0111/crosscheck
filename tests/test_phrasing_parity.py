"""One phrasing model across CLI, API, MCP and direct orchestrator calls."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset, demo_saas_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore


def _run(question, tmp_path, dataset=None):
    settings = Settings(db_path=str(tmp_path / "r.db"), data_dir=str(tmp_path / "var"))
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    outcomes = Orchestrator(settings, events, runs).start_all(
        question, dataset or demo_dataset(), pace_ms=0
    )
    return outcomes, events


def test_customer_segment_ranking_in_orchestrator(tmp_path):
    outcomes, events = _run(
        "Which customer segment had the highest net revenue in Q3?", tmp_path
    )
    assert len(outcomes) == 3 and all(o.answer is not None for o in outcomes)
    ranking = next(
        e.payload for e in events.read(outcomes[0].run_id) if e.type == "ranking.computed"
    )
    assert [row["label"] for row in ranking["ranking"]] == ["midmarket", "enterprise", "smb"]


def test_customer_segment_ranking_through_api(tmp_path):
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    app = create_app(settings, EventStore(settings.db_path), RunStore(settings.db_path))
    with TestClient(app) as client:
        response = client.post(
            "/api/runs",
            json={"question": "Which customer segment had the highest net revenue in Q3?"},
        )
        assert response.status_code == 200
        run_id = response.json()["run_id"]
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            detail = client.get(f"/api/runs/{run_id}").json()
            if detail.get("ranking") and detail["run"]["status"] in {
                "COMPLETED", "ESCALATED", "FAILED"
            }:
                break
            time.sleep(0.05)
    assert detail["run"]["status"] == "COMPLETED"
    assert detail["ranking"]["ranking"][0]["label"] == "midmarket"
    assert detail.get("comparison") is None


@pytest.mark.parametrize(
    "question, expected",
    [
        (
            "Compare Q2 and Q3 net revenue for enterprise customers",
            "comparison:",
        ),
        (
            "How much did net revenue grow from Q2 to Q3 for enterprise customers?",
            "comparison: Q2 2026 $51,367.48 -> Q3 2026 $97,653.58",
        ),
        (
            "How much did we make from enterprise customers in Q3?",
            "Verified answer: $97,653.58",
        ),
        (
            "How much did enterprise customers bring in during Q3?",
            "Verified answer: $97,653.58",
        ),
    ],
)
def test_natural_revenue_phrasings(question, expected, tmp_path, capsys, monkeypatch):
    from crosscheck import cli

    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["run", question]) == 0
    assert expected in capsys.readouterr().out


@pytest.mark.parametrize(
    "question",
    [
        "Which segment had the highest net revenue in Q3 in NA and APAC?",
        "Which region had the highest net revenue in Q3, NA or APAC?",
        "What was net revenue in Q3 for completed and refunded enterprise customers?",
    ],
)
def test_multi_value_constraints_are_refused_not_dropped(question, tmp_path):
    outcomes, events = _run(question, tmp_path)
    assert all(o.answer is None and o.receipt is None for o in outcomes)
    assert all(o.status.value == "ESCALATED" for o in outcomes)


def test_single_region_ranking_still_works(tmp_path):
    outcomes, events = _run(
        "Which segment had the highest net revenue in Q3 in NA?", tmp_path
    )
    assert len(outcomes) == 3 and all(o.answer is not None for o in outcomes)
    ranking = next(
        e.payload for e in events.read(outcomes[0].run_id) if e.type == "ranking.computed"
    )
    assert ranking["ranking"][0]["value"] >= ranking["ranking"][1]["value"]


def test_cli_ranking_summary_comes_after_all_parts(tmp_path, capsys, monkeypatch):
    from crosscheck import cli

    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["run", "Which segment had the highest net revenue in Q3?"]) == 0
    out = capsys.readouterr().out
    assert "Verified answer (part 3/3):" in out
    assert out.index("ranking:") > out.index("Verified answer (part 3/3):")
    assert "ranking: 1. midmarket: $107,655.67" in out


def test_single_day_question_answers_only_that_day_and_verifies(tmp_path):
    from crosscheck.receipts import verify_receipt

    outcomes, events = _run("How many orders were there on 2026-03-12?", tmp_path)
    assert outcomes[0].answer is not None and outcomes[0].answer.value == 3.0
    assert outcomes[0].receipt is not None
    assert outcomes[0].receipt.filters == {"start": "2026-03-12", "end": "2026-03-12"}
    checks = verify_receipt(outcomes[0].receipt, demo_dataset(), events=events)
    assert all(check.ok for check in checks)


def test_numeric_threshold_question_escalates_without_a_receipt(tmp_path):
    outcomes, events = _run("How many orders were there in Q3 2026 > $500?", tmp_path)
    assert all(o.answer is None and o.receipt is None for o in outcomes)
    assert all(o.status.value == "ESCALATED" for o in outcomes)


def test_grouped_question_cannot_both_filter_and_group_same_dimension(tmp_path):
    outcomes, _ = _run(
        "Which segment had the highest net revenue for enterprise customers in Q3?",
        tmp_path,
    )
    assert all(o.answer is None and o.receipt is None for o in outcomes)
    assert all(o.status.value == "ESCALATED" for o in outcomes)


def test_grouping_saas_mrr_by_status_is_refused_not_invented(tmp_path):
    outcomes, _ = _run(
        "Which status had the highest MRR?", tmp_path, dataset=demo_saas_dataset()
    )
    assert all(o.answer is None and o.receipt is None for o in outcomes)
    assert all(o.status.value == "ESCALATED" for o in outcomes)


def test_grouping_by_region_with_a_segment_filter_still_verifies(tmp_path):
    outcomes, _ = _run(
        "Which region had the highest net revenue for enterprise customers in Q3?",
        tmp_path,
    )
    assert len(outcomes) == 3 and all(o.answer is not None for o in outcomes)
    assert all(o.receipt is not None for o in outcomes)
    for outcome in outcomes:
        assert outcome.receipt is not None
        assert outcome.receipt.filters.get("segment") == "enterprise"


@pytest.mark.parametrize(
    "question",
    [
        "What was net revenue in Q3 of last year?",
        "What was net revenue in the previous year?",
        "What was net revenue in March of last year?",
    ],
)
def test_empty_relative_periods_escalate_without_a_receipt(question, tmp_path):
    outcomes, _ = _run(question, tmp_path)
    assert all(outcome.status.value == "ESCALATED" for outcome in outcomes)
    assert all(outcome.answer is None and outcome.receipt is None for outcome in outcomes)


def test_relative_quarter_with_data_verifies(tmp_path):
    from crosscheck.receipts import verify_receipt

    outcomes, events = _run("What was net revenue in Q3 of this year?", tmp_path)
    assert outcomes[0].answer is not None and outcomes[0].answer.value > 0
    assert outcomes[0].receipt is not None
    checks = verify_receipt(outcomes[0].receipt, demo_dataset(), events=events)
    assert all(check.ok for check in checks)


def test_exclusion_question_escalates_with_an_exclusion_reason(tmp_path):
    outcomes, events = _run(
        "What was net revenue in Q3 for enterprise customers excluding cancelled orders?",
        tmp_path,
    )
    assert all(o.status.value == "ESCALATED" and o.answer is None for o in outcomes)
    reason = " ".join(
        str(e.payload.get("reason", "")) for e in events.read(outcomes[0].run_id)
    )
    assert "exclusion" in reason


@pytest.mark.parametrize(
    "question",
    [
        "How many orders were there in Q3 for enterprise customers or customers in EMEA?",
        "How many orders were there in July 2026 or Q4?",
    ],
)
def test_union_and_mixed_period_questions_escalate_without_a_receipt(question, tmp_path):
    outcomes, _ = _run(question, tmp_path)
    assert all(outcome.status.value == "ESCALATED" for outcome in outcomes)
    assert all(outcome.answer is None and outcome.receipt is None for outcome in outcomes)
