import json

import pytest

from crosscheck import cli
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

QUESTION = "How much did net revenue change from Q2 to Q3 for enterprise customers?"


@pytest.fixture
def planner():
    dataset, budget = demo_dataset(), Budget()
    return Planner(None, budget, Toolbox(dataset, SQLSandbox(dataset), budget))


def test_quarters_become_self_contained_claims(planner):
    plan = planner.plan(QUESTION)
    assert "[compare periods=" in plan.success_criteria
    assert [sq.filters for sq in plan.sub_questions] == [
        {"segment": "enterprise", "start": "2026-04-01", "end": "2026-06-30"},
        {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"},
    ]
    for sq in plan.sub_questions:
        [parsed] = planner.plan(sq.question).sub_questions
        assert parsed.metric == sq.metric == "revenue"
        assert parsed.filters == sq.filters


@pytest.mark.parametrize("question", [
    QUESTION,
    "Compare net revenue in Q2 and Q3 for enterprise customers",
    "Compare net revenue between Q2 2026 and Q3 2026 for enterprise customers",
])
def test_comparison_links_two_verified_receipts(question):
    events, dataset = EventStore(), demo_dataset()
    outcomes = Orchestrator(Settings(), events, RunStore()).start_all(question, dataset, pace_ms=0)
    assert len(outcomes) == 2
    for outcome in outcomes:
        assert outcome.status is RunStatus.COMPLETED
        assert all(check.ok for check in verify_receipt(outcome.receipt, dataset))
    [event] = [
        e for o in outcomes for e in events.read(o.run_id) if e.type == "comparison.computed"
    ]
    assert event.run_id == outcomes[0].run_id
    a, b = [o.answer.value for o in outcomes]
    assert event.payload["labels"] == ["Q2 2026", "Q3 2026"]
    assert event.payload["values"] == [a, b]
    assert event.payload["delta"] == pytest.approx(b - a, abs=0.01)
    assert event.payload["pct_change"] == pytest.approx((b - a) / a * 100)
    assert [p["receipt_hash"] for p in event.payload["parts"]] == [
        o.receipt.receipt_hash for o in outcomes
    ]


@pytest.mark.parametrize("question", [
    "Compare net revenue and order count in Q2 and Q3",
    "Compare net revenue in Q2 and Q3 for a made-up segment",
    "Compare net revenue in Q2 and Q3 and Q4",
])
def test_invalid_comparison_is_refused(planner, question):
    with pytest.raises(UnsupportedQuestion):
        planner.plan(question)
    events = EventStore()
    [outcome] = Orchestrator(Settings(), events, RunStore()).start_all(question, demo_dataset())
    assert outcome.answer is None
    assert not any(e.type == "comparison.computed" for e in events.read(outcome.run_id))


def test_comparison_cli(tmp_path, monkeypatch, capsys):
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["run", QUESTION]) == 0
    line = "comparison: Q2 2026 $51,367.48 -> Q3 2026 $97,653.58 (change $46,286.10, 90.11%)"
    assert line in capsys.readouterr().out.splitlines()
    assert cli.main(["run", QUESTION.replace("Q2 to Q3", "Q3 to Q2")]) == 0
    assert "(change -$46,286.10, -47.40%)" in capsys.readouterr().out
    assert cli.main(["run", QUESTION, "--json"]) == 0
    receipts = json.loads(capsys.readouterr().out)
    assert len(receipts) == 2 and all(r["receipt_hash"] for r in receipts)


@pytest.mark.parametrize("json_mode", [False, True])
def test_escalated_second_part_withholds_comparison(tmp_path, monkeypatch, capsys, json_mode):
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    first = []

    def refuse(self, sub_question, dataset, **kwargs):
        first.append(kwargs["run_id"].removesuffix("-p1"))
        return self.start(
            "What was revenue for a made-up segment?", dataset, run_id=kwargs["run_id"]
        )

    monkeypatch.setattr(Orchestrator, "start_part", refuse)
    assert cli.main(["run", QUESTION] + (["--json"] if json_mode else [])) != 0
    stdout = capsys.readouterr().out
    assert "Verified answer:" not in stdout and "receipt_hash" not in stdout
    assert RunStore(settings.db_path).get_receipt(first[0]) is not None
    events = EventStore(settings.db_path).read(first[0])
    assert not any(e.type == "comparison.computed" for e in events)
