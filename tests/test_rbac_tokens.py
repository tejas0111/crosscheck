"""Role permissions and actor attribution across the API worker boundary."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_api import _csv_upload, _wait_for

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse

TOKENS = "alice:admin:tokA,bob:analyst:tokB,carol:reader:tokC"
ADMIN = {"Authorization": "Bearer tokA"}
ANALYST = {"Authorization": "Bearer tokB"}
READER = {"Authorization": "Bearer tokC"}
QUESTION = "What was net revenue in Q3 for enterprise customers?"


def test_parse_tokens(monkeypatch):
    monkeypatch.setenv("CROSSCHECK_TOKENS", " a.b-1_:admin:one; ;bob:analyst:two,,c:reader:three")
    assert Settings().parsed_tokens() == [
        ("a.b-1_", "admin", "one", None), ("bob", "analyst", "two", None),
        ("c", "reader", "three", None),
    ]
    assert Settings(tokens=" ,; ").parsed_tokens() == []


@pytest.mark.parametrize("entry", [
    "bad label:reader:x", "a" * 41 + ":reader:x", ":admin:x", "a:owner:x",
    "a:admin", "a:admin:", "a:reader:x:y", "a:reader:tokA",
])
def test_bad_tokens_fail_at_app_creation(entry):
    with pytest.raises(ValueError, match="CROSSCHECK_TOKENS") as exc:
        create_app(Settings(tokens=f"{TOKENS},{entry}"))
    assert "tokA" not in str(exc.value)


@pytest.fixture
def client(tmp_path):
    app = create_app(
        Settings(tokens=TOKENS, actor="fallback", data_dir=str(tmp_path)),
        EventStore(), RunStore(), Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    with TestClient(app) as client:
        yield client


def test_identity_and_public_probe(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/runs").status_code == 401
    assert client.get("/api/runs?token=tokC").status_code == 401
    assert client.get("/api/whoami", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/whoami", headers=ANALYST).json() == {
        "actor": "bob", "role": "analyst", "scopes": "all",
    }
    assert "/api/whoami" in client.get("/api/openapi.json", headers=READER).json()["paths"]


def test_analyst_creates_reader_verifies(client):
    assert client.get("/api/runs", headers=READER).status_code == 200
    denied = client.post("/api/runs", headers=READER, json={"question": QUESTION})
    assert denied.status_code == 403
    assert denied.json() == {"detail": "role 'reader' may not POST /api/runs"}
    client.headers.update(ANALYST)
    result = client.post("/api/runs", json={"question": QUESTION})
    assert result.status_code in {200, 202}
    run_id = result.json()["run_id"]
    assert _wait_for(client, run_id)["run"]["status"] == "COMPLETED"
    del client.headers["Authorization"]
    url = f"/api/runs/{run_id}"
    assert client.get(f"{url}/events?token=tokC").status_code == 200
    events = client.get(f"{url}/events.json", headers=READER).json()
    assert events[0]["type"] == "run.created"
    assert events[0]["payload"]["actor"] == "bob"
    assert client.post(f"{url}/resume", headers=READER).status_code == 403
    assert client.post(f"{url}/verify", headers=READER).json()["ok"] is True


def test_only_admin_mutates_datasets(client):
    name, files = _csv_upload()
    assert client.post("/api/datasets", headers=ANALYST).status_code == 403
    upload = client.post("/api/datasets", headers=ADMIN, data={"name": name}, files=files)
    assert upload.status_code == 201
    assert client.delete(f"/api/datasets/{name}", headers=ANALYST).status_code == 403
    assert client.delete(f"/api/datasets/{name}", headers=ADMIN).status_code == 200


def test_resume_before_worker_started(client):
    state = client.app.state
    dataset = state.warehouse.default()
    state.runs.create_run("run_ab", QUESTION, dataset.name, state.orchestrator.config_for(dataset))
    client.headers.update(ANALYST)
    assert client.post("/api/runs/run_ab/resume").status_code == 202
    assert _wait_for(client, "run_ab")["run"]["status"] == "COMPLETED"
    assert state.events.read("run_ab")[0].payload["actor"] == "bob"


def test_direct_run_uses_fallback(client):
    state = client.app.state
    run = state.orchestrator.start(QUESTION, state.warehouse.default())
    assert state.events.read(run.run_id)[0].payload["actor"] == "fallback"
