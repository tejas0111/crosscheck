"""Retention: pruning must cascade, keep the newest runs, and never touch the rest."""

from __future__ import annotations

import time

from crosscheck.cli import main
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore

QUESTION = "What was net revenue in Q3 for enterprise customers?"


def seed(db: str, count: int = 3) -> list[str]:
    events, runs = EventStore(db), RunStore(db)
    ids = []
    for _ in range(count):
        outcome = Orchestrator(Settings(db_path=db), events, runs).start(QUESTION, demo_dataset())
        ids.append(outcome.run_id)
        time.sleep(0.01)  # created_at ordering
    return ids


def test_prune_keeps_the_newest_and_cascades(tmp_path):
    db = str(tmp_path / "prune.db")
    ids = seed(db)
    events, runs = EventStore(db), RunStore(db)
    assert len(runs.list_runs()) == 3

    assert main(["prune", "--db", db, "--keep", "1"]) == 0

    remaining = runs.list_runs()
    assert [record["id"] for record in remaining] == [ids[-1]]
    # the old runs are gone everywhere, the kept one is untouched
    for old in ids[:-1]:
        assert events.read(old) == []
        assert runs.get_receipt(old) is None
        assert runs.get_run(old) is None
    assert events.read(ids[-1])
    assert runs.get_receipt(ids[-1]) is not None


def test_prune_dry_run_changes_nothing(tmp_path):
    db = str(tmp_path / "dry.db")
    seed(db, count=2)
    runs = RunStore(db)
    before = [record["id"] for record in runs.list_runs()]
    assert main(["prune", "--db", db, "--keep", "1", "--dry-run"]) == 0
    assert [record["id"] for record in runs.list_runs()] == before
