"""JSON output keeps sealed multi-part summaries alongside the receipts."""

from __future__ import annotations

import json

import pytest

from crosscheck import cli
from crosscheck.config import Settings


@pytest.fixture
def settings(tmp_path, monkeypatch):
    value = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: value)
    return value


def test_comparison_json_attaches_derived_summary(settings, tmp_path, capsys):
    question = "How much did net revenue change from Q2 to Q3 for enterprise customers?"
    assert cli.main(["run", question, "--json"]) == 0
    receipts = json.loads(capsys.readouterr().out)
    assert len(receipts) == 2
    summary = receipts[0]["derived"]["comparison"]
    assert summary["labels"] == ["Q2 2026", "Q3 2026"]
    assert summary["delta"] == pytest.approx(46286.10, abs=0.01)
    assert receipts[1]["derived"]["comparison"] == summary
    path = tmp_path / "comparison.json"
    path.write_text(json.dumps(receipts))
    assert cli.main(["verify", str(path), "--db", settings.db_path]) == 0
    assert "RECEIPT VERIFIED" in capsys.readouterr().out


def test_ranking_json_attaches_ranking(settings, capsys):
    assert cli.main(["run", "Which segment had the highest net revenue in Q3?", "--json"]) == 0
    receipts = json.loads(capsys.readouterr().out)
    assert len(receipts) == 3
    ranking = receipts[0]["derived"]["ranking"]["ranking"]
    assert [row["label"] for row in ranking] == ["midmarket", "enterprise", "smb"]


def test_trend_json_attaches_series(settings, capsys):
    question = "What was the monthly trend of net revenue in 2026 for enterprise customers?"
    assert cli.main(["run", question, "--json"]) == 0
    receipts = json.loads(capsys.readouterr().out)
    assert len(receipts) == 12
    series = receipts[0]["derived"]["series"]
    assert len(series["points"]) == 12
    assert series["direction"] == "down"


def test_single_receipt_json_has_no_derived_key(settings, capsys):
    assert cli.main(["run", "What was net revenue in Q3 for enterprise customers?", "--json"]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert "derived" not in receipt


def test_escalated_json_includes_reason(settings, capsys):
    assert cli.main(["run", "What is the CEO's favorite color?", "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "ESCALATED"
    assert payload["answer"] is None
    assert payload["escalation"]["reason"]


def test_incomplete_comparison_json_includes_escalation(settings, capsys, monkeypatch):
    from crosscheck.orchestrator import Orchestrator

    def refuse_second(self, sub_question, dataset, **kwargs):
        return self.start(
            "What was revenue for a made-up segment?", dataset, run_id=kwargs["run_id"]
        )

    monkeypatch.setattr(Orchestrator, "start_part", refuse_second)
    code = cli.main(
        ["run", "How much did net revenue change from Q2 to Q3 for enterprise customers?",
         "--json"]
    )
    assert code != 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "ESCALATED"
    assert payload["answer"] is None
    assert payload["escalation"]["reason"]


def test_json_mode_stdout_is_pure_json(settings, capsys):
    question = (
        "What was the monthly trend of net revenue in 2026 for enterprise customers?"
    )
    assert cli.main(["run", question, "--json"]) == 0
    captured = capsys.readouterr()
    receipts = json.loads(captured.out)
    assert len(receipts) == 12
    assert "backend:" not in captured.out
    assert "backend:" not in captured.err


def test_json_mode_accepts_customer_segment_phrasing(settings, capsys):
    question = "Which customer segment had the highest net revenue in Q3?"
    assert cli.main(["run", question, "--json"]) == 0
    receipts = json.loads(capsys.readouterr().out)
    assert len(receipts) == 3
    ranking = receipts[0]["derived"]["ranking"]["ranking"]
    assert [row["label"] for row in ranking] == ["midmarket", "enterprise", "smb"]
    assert cli.main(["run", question]) == 0
    assert "ranking: 1. midmarket: $107,655.67" in capsys.readouterr().out
