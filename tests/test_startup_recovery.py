"""A restart must not leave interrupted runs permanently stuck in CHALLENGING."""

from __future__ import annotations

import contextlib
import time
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse


class ProcessKilled(BaseException):
    """Simulates an abrupt process death that bypasses normal exception handling."""


def _make_interrupted_run(db: str) -> str:
    events, runs = EventStore(db), RunStore(db)
    orchestrator = Orchestrator(Settings(db_path=db), events, runs)
    original = orchestrator._transition

    def crash_at_challenging(ctx, facts, to):
        result = original(ctx, facts, to)
        if to is RunStatus.CHALLENGING:
            raise ProcessKilled("simulated process death")
        return result

    orchestrator._transition = crash_at_challenging  # type: ignore[method-assign]
    with contextlib.suppress(ProcessKilled):
        orchestrator.start(
            "What was net revenue in Q3 for enterprise customers?",
            replace(demo_dataset(), name="demo"),
            pace_ms=0,
        )
    run_id = runs.list_runs()[0]["id"]
    assert runs.get_run(run_id)["status"] == RunStatus.CHALLENGING
    return run_id


def test_app_startup_reconciles_orphaned_in_flight_runs(tmp_path):
    db = str(tmp_path / "runs.db")
    run_id = _make_interrupted_run(db)
    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(Settings(db_path=db), EventStore(db), RunStore(db), warehouse)

    with TestClient(app) as client:
        deadline = time.monotonic() + 90
        record = None
        while time.monotonic() < deadline:
            record = client.get(f"/api/runs/{run_id}").json()["run"]
            if record["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
                break
            time.sleep(0.05)
        assert record is not None
        assert record["status"] != "CHALLENGING"
        events = client.get(f"/api/runs/{run_id}/events.json").json()
        assert any(e["type"] == "run.resumed" for e in events)
        if record["status"] == "COMPLETED":
            assert client.post(f"/api/runs/{run_id}/verify").json()["ok"] is True
    app.state.manager.shutdown()
