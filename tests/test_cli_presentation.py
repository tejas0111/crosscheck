import json

import pytest

from crosscheck import cli
from crosscheck.config import Settings
from crosscheck.store import RunStore

RELATIVE = "What was net revenue last quarter for enterprise customers?"
RANKING = "Which customer segment had the highest net revenue in Q3?"
PERIOD = "period: 2026-07-01..2026-09-30"
ASSURANCE = "assurance: same-snapshot · external_truth: False · model_mode: offline-policy"


@pytest.fixture
def db(tmp_path, monkeypatch):
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    return settings.db_path


def test_run_shows_resolved_period_and_assurance(db, capsys):
    assert cli.main(["run", RELATIVE]) == 0
    output = capsys.readouterr()
    assert PERIOD in output.out
    assert ASSURANCE in output.out
    assert "external_truth: False" in output.out
    assert output.err.count("backend: ") == 1
    assert "backend: " not in output.out


def test_run_shows_verified_ranking_on_stdout(db, capsys):
    assert cli.main(["run", RANKING]) == 0
    output = capsys.readouterr()
    assert "ranking: 1. midmarket: $107,655.67" in output.out
    assert "Verified ranking:" not in output.err
    assert output.out.count(PERIOD) == 3
    assert output.out.count(ASSURANCE) == 3


def test_run_json_stdout_is_only_the_receipt(db, capsys):
    assert cli.main(["run", RELATIVE, "--json"]) == 0
    stdout = capsys.readouterr().out
    receipt = RunStore(db).get_receipt(json.loads(stdout)["run_id"])
    assert receipt is not None
    assert stdout == json.dumps(receipt.model_dump(), indent=2) + "\n"


@pytest.mark.parametrize(("operator", "period"), [
    ("from", "2026-03-12.."), ("before", "..2026-03-11"),
])
def test_one_sided_period_discloses_inclusive_bound(db, capsys, operator, period):
    assert cli.main(["run", f"order count {operator} 2026-03-12"]) == 0
    assert f"period: {period}" in capsys.readouterr().out.splitlines()


def test_unscoped_total_discloses_the_all_dates_scope(db, capsys):
    assert cli.main(["run", "How much revenue did we make?"]) == 0
    output = capsys.readouterr()
    assert "period: all dates in dataset (unscoped)" in output.out
