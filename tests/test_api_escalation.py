"""Run details distinguish unsupported questions from execution failures."""

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.warehouse import Warehouse


@pytest.fixture
def client(tmp_path):
    app = create_app(
        Settings(db_path=str(tmp_path / "runs.db")),
        warehouse=Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    with TestClient(app) as client:
        yield client


def _run(client, question):
    response = client.post("/api/runs", json={"question": question})
    assert response.status_code == 200
    run_id = response.json()["run_id"]
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        detail = client.get(f"/api/runs/{run_id}").json()
        status = detail["run"]["status"]
        # Status can change just before the escalation event is appended.
        if status in {"COMPLETED", "FAILED"} or (status == "ESCALATED" and detail["escalation"]):
            return detail
        time.sleep(0.05)
    pytest.fail("run did not finish")


def test_unverifiable_question_explains_escalation(client):
    detail = _run(client, "What is the CEO's favorite color?")
    assert detail["run"]["status"] == "ESCALATED"
    assert detail["answer"] is None
    assert "verify" in detail["escalation"]["reason"].lower()
    assert detail["failure"] is None


def test_completed_run_has_no_escalation_or_failure(client):
    detail = _run(client, "What was net revenue in Q3 for enterprise customers?")
    assert detail["run"]["status"] == "COMPLETED"
    assert detail["escalation"] is None
    assert detail["failure"] is None


def test_detail_returns_latest_failure_payload(client):
    state = client.app.state
    state.runs.create_run("run_failed", "Test question", "demo", {})
    for error in ("first", "second"):
        state.events.append("run_failed", "run.failed", "system", {"error": error})
    detail = client.get("/api/runs/run_failed").json()
    assert detail["failure"] == {"error": "second"}
    assert detail["escalation"] is None


def test_console_renders_escalation_reason():
    script = Path("web/assets/console.js").read_text()
    assert "detail.escalation?.reason" in script
    assert "Escalated (reason on server)" in script
