import pytest

from crosscheck.agents.planner import Planner
from crosscheck.budget import Budget
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.intent import UnsupportedQuestion
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.registry import Toolbox
from crosscheck.tools.sql import SQLSandbox

QUESTION = "What's our revenue in Q3 for enterprise customers?"


@pytest.fixture
def planner():
    dataset, budget = demo_dataset(), Budget()
    return Planner(None, budget, Toolbox(dataset, SQLSandbox(dataset), budget))


@pytest.mark.parametrize("question, metric", [
    (QUESTION, "revenue"),
    ("Tell me the net revenue in Q3 for enterprise customers.", "revenue"),
    ("How much revenue did enterprise customers bring in during Q3?", "revenue"),
    ("How many orders did enterprise customers place in Q3?", "order_count"),
    ("What’s our revenue in Q3 for enterprise customers?", "revenue"),
    ("Whats our revenue in Q3 for enterprise customers?", "revenue"),
    ("Please show me net revenue for enterprise customers in Q3", "revenue"),
    ("Net revenue earned by enterprise customers in Q3?", "revenue"),
    ("Show enterprise revenue over Q3", "revenue"),
])
def test_ordinary_phrasing_preserves_claim(planner, question, metric):
    [claim] = planner.plan(question).sub_questions
    assert claim.metric == metric
    assert claim.filters == {
        "segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"
    }


@pytest.mark.parametrize("question", [
    "What is the median net revenue in Q3 for enterprise customers?",
    "What will net revenue be in Q4 for enterprise customers?",
    "What'll net revenue be in Q4 for enterprise customers?",
    "What percentage of revenue was refunded in Q3?",
    "What was the net revenue forecast for Q3?",
    "Predict net revenue in Q3",
    "Show net revenue next year",
    "How many orders over $100 were placed in Q3?",
    "Net revenue earned by customer in Q3?",
    "Show net revenue by enterprise customer in Q3",
    "How’s net revenue in Q3?",
])
def test_unsupported_analysis_still_refused(planner, question):
    with pytest.raises(UnsupportedQuestion):
        planner.plan(question)


def test_contracted_question_has_verified_answer(tmp_path):
    events, dataset = EventStore(), demo_dataset()
    orchestrator = Orchestrator(Settings(data_dir=str(tmp_path)), events, RunStore())
    outcome = orchestrator.start(QUESTION, dataset, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    verdicts = [
        e.payload["kind"] for e in events.read(outcome.run_id) if e.type == "verdict.rendered"
    ]
    assert verdicts[-1] == "ACCEPTED"
    assert outcome.answer is not None and outcome.answer.confidence == "verified"
    assert outcome.answer.value == pytest.approx(97653.58, abs=0.001)
    assert outcome.receipt is not None
    checks = verify_receipt(outcome.receipt, dataset)
    assert checks and all(check.ok for check in checks)
