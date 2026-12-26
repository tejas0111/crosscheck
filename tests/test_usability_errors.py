import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from crosscheck import cli
from crosscheck.config import Settings
from crosscheck.dataset import load_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore

QUESTION = "What was net revenue in Q3?"


@pytest.mark.parametrize("store", [EventStore, RunStore])
def test_directory_is_not_a_database(store, tmp_path):
    with pytest.raises(ValueError, match="directory.*SQLite database file"):
        store(str(tmp_path))


@pytest.mark.parametrize("store", [EventStore, RunStore])
def test_nested_database_and_special_paths(store, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for path in (":memory:", "", "file:memdb?mode=memory"):
        store(path).close()
    assert not list(tmp_path.iterdir())
    db = tmp_path / "nested" / "audit" / "runs.db"
    store(str(db)).close()
    assert db.is_file()


def test_cli_directory_error(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSCHECK_DB", str(tmp_path))
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", str(tmp_path / "var"))
    result = subprocess.run(
        [sys.executable, "-m", "crosscheck.cli", "run", QUESTION],
        capture_output=True, text=True,
    )
    assert result.returncode == 2
    assert result.stderr.startswith(f"crosscheck: {str(tmp_path)!r} is a directory")
    assert "SQLite database file" in result.stderr and "Traceback" not in result.stderr


def test_tickets_without_contracts_explains_escalation(tmp_path):
    dataset = load_dataset(Path("data/tickets-demo"))
    settings = Settings(data_dir=str(tmp_path), metric_contracts="")
    events = EventStore()
    outcome = Orchestrator(settings, events, RunStore()).start(
        "How many open tickets in Q3?", dataset, pace_ms=0,
    )
    assert outcome.status is RunStatus.ESCALATED
    reason = next(e.payload["reason"] for e in events.read(outcome.run_id)
                  if e.type == "run.escalated")
    assert "['tickets']" in reason and "CROSSCHECK_METRIC_CONTRACTS" in reason
    assert "docs/METRIC_CONTRACTS.md" in reason


@pytest.mark.parametrize("all_runs", [False, True])
def test_verify_missing_events(tmp_path, monkeypatch, capsys, all_runs):
    db = str(tmp_path / "runs.db")
    settings = Settings(db_path=db, data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["run", QUESTION, "--json"]) == 0
    receipt = capsys.readouterr().out
    run_id = json.loads(receipt)["run_id"]
    if all_runs:
        with sqlite3.connect(db) as conn:
            conn.execute("DELETE FROM events")
        args = ["verify-all"]
    else:
        path = tmp_path / "receipt.json"
        path.write_text(receipt)
        db = str(tmp_path / "empty.db")
        args = ["verify", str(path)]
    assert cli.main([*args, "--db", db]) == 1
    assert f"no events for run {run_id} in {db}" in capsys.readouterr().out

