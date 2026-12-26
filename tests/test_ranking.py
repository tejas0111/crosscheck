"""Ranking questions become one verified receipt per candidate plus an auditable ranking."""

from __future__ import annotations

import time
from pathlib import Path

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore

QUESTION = "Which segment had the highest net revenue in Q3?"


def test_ranking_question_emits_verified_parts_and_sorted_ranking_event():
    events, runs = EventStore(), RunStore()
    outcomes = Orchestrator(Settings(), events, runs).start_all(
        QUESTION, demo_dataset(), pace_ms=0
    )
    assert len(outcomes) >= 3
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    assert all(runs.get_receipt(o.run_id) is not None for o in outcomes)

    ranked = [
        event
        for event in events.read(outcomes[0].run_id)
        if event.type == "ranking.computed"
    ]
    assert ranked
    rows = ranked[-1].payload["ranking"]
    assert len(rows) == len(outcomes)
    values = [row["value"] for row in rows]
    assert values == sorted(values, reverse=True)
    assert ranked[-1].payload["direction"] == "highest"


def test_api_run_detail_exposes_the_verified_ranking(tmp_path):
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.warehouse import Warehouse

    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(
        Settings(data_dir=str(tmp_path / "var")),
        EventStore(),
        RunStore(),
        warehouse,
    )
    with TestClient(app) as client:
        response = client.post("/api/runs", json={"question": QUESTION})
        assert response.status_code == 200
        run_id = response.json()["run_id"]
        deadline = time.monotonic() + 90
        detail = {}
        while time.monotonic() < deadline:
            detail = client.get(f"/api/runs/{run_id}").json()
            if detail["ranking"] is not None:
                break
            time.sleep(0.05)
        assert detail["ranking"] is not None
        assert detail["ranking"]["direction"] == "highest"
        values = [row["value"] for row in detail["ranking"]["ranking"]]
        assert values == sorted(values, reverse=True)


def test_region_ranking_is_decomposed_and_verified():
    events, runs = EventStore(), RunStore()
    outcomes = Orchestrator(Settings(), events, runs).start_all(
        "Which region had the lowest net revenue in Q3?", demo_dataset(), pace_ms=0
    )
    assert len(outcomes) >= 3
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    ranked = [
        e for e in events.read(outcomes[0].run_id) if e.type == "ranking.computed"
    ]
    assert ranked
    assert ranked[-1].payload["dimension"] == "region"
    assert ranked[-1].payload["direction"] == "lowest"
    values = [row["value"] for row in ranked[-1].payload["ranking"]]
    assert values == sorted(values)


def test_grouping_by_status_produces_one_verified_receipt_per_status():
    events, runs = EventStore(), RunStore()
    outcomes = Orchestrator(Settings(), events, runs).start_all(
        "What was net revenue by status in Q3?", demo_dataset(), pace_ms=0
    )
    assert len(outcomes) >= 3
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    statuses = {
        runs.get_receipt(o.run_id).filters.get("status")  # type: ignore[union-attr]
        for o in outcomes
    }
    assert {"completed", "cancelled", "refunded"} <= statuses
