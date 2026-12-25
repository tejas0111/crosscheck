import pytest

from crosscheck.agents.planner import Planner
from crosscheck.budget import Budget
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset, demo_saas_dataset
from crosscheck.events import EventStore
from crosscheck.intent import UnsupportedQuestion
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.registry import Toolbox
from crosscheck.tools.sql import SQLSandbox

QUESTION = "Compare net revenue for enterprise and smb in Q3"


def _planner(dataset):
    budget = Budget()
    return Planner(None, budget, Toolbox(dataset, SQLSandbox(dataset), budget))


@pytest.mark.parametrize("pair", [
    "for enterprise and smb", "between enterprise and smb", "for enterprise vs smb",
    "enterprise vs smb",
])
def test_segment_parts_are_self_contained(pair):
    planner = _planner(demo_dataset())
    plan = planner.plan(f"Compare net revenue {pair} in Q3")
    assert "[compare entities=enterprise->smb]" in plan.success_criteria
    for sq, segment in zip(plan.sub_questions, ["enterprise", "smb"], strict=True):
        assert sq.filters == {"start": "2026-07-01", "end": "2026-09-30", "segment": segment}
        [parsed] = planner.plan(sq.question).sub_questions
        assert parsed.metric == sq.metric == "revenue"
        assert parsed.filters == sq.filters


def test_shared_filters_and_pair_order():
    plan = _planner(demo_dataset()).plan(
        "Compare order count for SMB vs midmarket in Q3 2025 in EMEA with status completed"
    )
    assert [sq.filters for sq in plan.sub_questions] == [
        {"segment": s, "start": "2025-07-01", "end": "2025-09-30",
         "region": "EMEA", "status": "completed"} for s in ("smb", "midmarket")
    ]


@pytest.mark.parametrize("question", [
    QUESTION.replace("smb", "unknown"), QUESTION.replace("smb", "enterprise"),
    QUESTION.replace("net revenue", "net revenue and order count"),
    QUESTION.removesuffix(" in Q3"), QUESTION + " and Q4", QUESTION + " for midmarket",
    QUESTION + " in January 2026",
])
def test_invalid_pair_is_refused(question):
    with pytest.raises(UnsupportedQuestion):
        _planner(demo_dataset()).plan(question)


def test_mrr_cannot_have_a_quarter():
    with pytest.raises(UnsupportedQuestion, match="point in time"):
        _planner(demo_saas_dataset()).plan(QUESTION.replace("net revenue", "MRR") + " 2026")


def test_comparison_links_verified_segments():
    events, dataset = EventStore(), demo_dataset()
    outcomes = Orchestrator(Settings(), events, RunStore()).start_all(QUESTION, dataset, pace_ms=0)
    assert len(outcomes) == 2
    for outcome in outcomes:
        assert outcome.status is RunStatus.COMPLETED
        assert all(check.ok for check in verify_receipt(outcome.receipt, dataset))
    [event] = [
        e for o in outcomes for e in events.read(o.run_id) if e.type == "comparison.computed"
    ]
    a, b = [o.answer.value for o in outcomes]
    assert [a, b] == pytest.approx([97653.58, 88172.10], abs=0.01)
    assert event.run_id == outcomes[0].run_id
    assert event.payload["labels"] == ["enterprise", "smb"]
    assert event.payload["values"] == [a, b]
    assert event.payload["delta"] == pytest.approx(b - a)
    assert event.payload["pct_change"] == pytest.approx((b - a) / a * 100)
    assert [p["receipt_hash"] for p in event.payload["parts"]] == [
        o.receipt.receipt_hash for o in outcomes
    ]


def test_incomplete_pair_withholds_comparison(monkeypatch):
    def refuse(self, sub_question, dataset, **kwargs):
        return self.start(
            "What was revenue for a made-up segment?", dataset, run_id=kwargs["run_id"]
        )

    monkeypatch.setattr(Orchestrator, "start_part", refuse)
    events = EventStore()
    first, second = Orchestrator(Settings(), events, RunStore()).start_all(
        QUESTION, demo_dataset(), pace_ms=0
    )
    assert first.receipt and second.receipt is None
    assert not any(e.type == "comparison.computed" for e in events.read(first.run_id))
