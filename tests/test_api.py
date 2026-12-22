"""API surface: start a run, stream it, fetch and verify the receipt."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.store import RunStore


@pytest.fixture(scope="module")
def client():
    app = create_app(Settings(), EventStore(), RunStore(), demo_dataset())
    with TestClient(app) as test_client:
        yield test_client
    app.state.manager.shutdown()


def _start_and_wait(
    client: TestClient, question: str = "What was net revenue in Q3 for enterprise customers?"
) -> str:
    response = client.post("/api/runs", json={"question": question})
    assert response.status_code == 200
    run_id = response.json()["run_id"]
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        record = client.get(f"/api/runs/{run_id}").json()
        if record["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
            return run_id
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_health(client):
    body = client.get("/api/health").json()
    assert body["ok"] is True
    assert body["dataset"] == "demo-warehouse-54"


def test_dataset_info(client):
    body = client.get("/api/demo/dataset").json()
    assert body["tables"]["orders"] == 620
    assert len(body["sha256"]) == 64


def test_full_run_over_http(client):
    run_id = _start_and_wait(client)
    record = client.get(f"/api/runs/{run_id}").json()
    assert record["run"]["status"] == "COMPLETED"
    assert record["answer"]["confidence"] == "verified"
    assert record["answer"]["display"] == "$97,653.58"
    assert record["receipt_hash"]
    assert len(record["claims"]) >= 3


def test_receipt_endpoint_and_verification(client):
    run_id = _start_and_wait(client)
    receipt = client.get(f"/api/runs/{run_id}/receipt").json()
    assert receipt["answer"]["value"] == pytest.approx(97653.58, abs=0.01)
    result = client.post(f"/api/runs/{run_id}/verify").json()
    assert result["ok"] is True
    assert all(check["ok"] for check in result["checks"])


def test_event_stream_replays_the_run(client):
    run_id = _start_and_wait(client)
    with client.stream("GET", f"/api/runs/{run_id}/events") as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "event: run.created" in body
    assert "event: verdict.rendered" in body
    assert "event: stream.end" in body


def test_unknown_run_is_404(client):
    assert client.get("/api/runs/run_nope").status_code == 404
    assert client.get("/api/runs/run_nope/events").status_code == 404


def test_short_question_is_rejected(client):
    assert client.post("/api/runs", json={"question": "hi"}).status_code == 422
