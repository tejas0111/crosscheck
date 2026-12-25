import calendar
import json

import pytest

from crosscheck import cli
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

QUESTION = "What was the monthly trend of net revenue in 2026 for enterprise customers?"


def planner(dataset):
    budget = Budget()
    return Planner(None, budget, Toolbox(dataset, SQLSandbox(dataset), budget))


@pytest.mark.parametrize("question", [
    QUESTION,
    "monthly trend of net revenue in 2026 for enterprise customers?",
    "Show the trend of net revenue by month in 2026 for enterprise customers",
    "net revenue month by month in 2026 for enterprise customers",
    "net revenue by month in 2026 for enterprise customers",
    "net revenue per month in 2026 for enterprise customers",
])
def test_monthly_plan(question):
    plan = planner(demo_dataset()).plan(question)
    assert plan.success_criteria.endswith("[series months=2026]")
    assert len(plan.sub_questions) == 12
    for month, part in enumerate(plan.sub_questions, 1):
        assert part.metric == "revenue"
        assert part.filters == {
            "segment": "enterprise",
            "start": f"2026-{month:02d}-01",
            "end": f"2026-{month:02d}-{calendar.monthrange(2026, month)[1]}",
        }


@pytest.mark.parametrize("period", ["", "in 2025 and 2026"])
def test_year_required(period):
    with pytest.raises(UnsupportedQuestion, match="exactly one year"):
        planner(demo_dataset()).plan(f"monthly trend of net revenue {period}")


def test_point_in_time():
    saas = planner(demo_saas_dataset())
    with pytest.raises(UnsupportedQuestion, match="point in time"):
        saas.plan("monthly trend of MRR in 2026")
    assert saas.plan("What was monthly recurring revenue?").sub_questions[0].metric == "mrr"


def test_verified_series():
    events, dataset = EventStore(), demo_dataset()
    outcomes = Orchestrator(Settings(), events, RunStore()).start_all(QUESTION, dataset, pace_ms=0)
    assert len(outcomes) == 12
    [event] = [e for o in outcomes for e in events.read(o.run_id) if e.type == "series.computed"]
    assert event.run_id == outcomes[0].run_id
    series = event.payload
    assert (series["frequency"], series["year"], series["metric"]) == ("month", 2026, "revenue")
    for i, (o, point) in enumerate(zip(outcomes, series["points"], strict=True), 1):
        assert o.status is RunStatus.COMPLETED
        assert all(check.ok for check in verify_receipt(o.receipt, dataset))
        assert point == {
            "label": f"{calendar.month_name[i]} 2026", "month": f"2026-{i:02d}",
            "run_id": o.run_id, "value": o.answer.value, "receipt_hash": o.receipt.receipt_hash,
        }
    first, last = outcomes[0].answer.value, outcomes[-1].answer.value
    assert (series["first"], series["last"]) == (first, last)
    assert series["change"] == pytest.approx(last - first)
    assert series["pct_change"] == pytest.approx((last - first) / first * 100)
    assert series["direction"] == ("up" if last > first else "down" if last < first else "flat")


def test_incomplete_series_is_withheld(monkeypatch):
    events = EventStore()
    runner = Orchestrator(Settings(), events, RunStore())
    start_part = runner.start_part

    def refuse_february(sub_question, dataset, **kwargs):
        if sub_question.id == "sq-2":
            return runner.start("Revenue for a made-up segment?", dataset, run_id=kwargs["run_id"])
        return start_part(sub_question, dataset, **kwargs)

    monkeypatch.setattr(runner, "start_part", refuse_february)
    outcomes = runner.start_all(QUESTION, demo_dataset(), pace_ms=0)
    assert sum(o.receipt is not None for o in outcomes) == 11
    assert not any(e.type == "series.computed" for o in outcomes for e in events.read(o.run_id))


def test_cli_series(tmp_path, monkeypatch, capsys):
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["run", QUESTION]) == 0
    assert "series: Jan 2026 $" in capsys.readouterr().out
    assert cli.main(["run", QUESTION, "--json"]) == 0
    receipts = json.loads(capsys.readouterr().out)
    assert len(receipts) == 12 and all(r["receipt_hash"] for r in receipts)
