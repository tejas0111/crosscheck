"""Dataset permissions apply to both run history and portable receipts."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_api import _csv_upload, _wait_for

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse

TOKENS = "admin:admin:tokA,bob:analyst:tokB@demo,car:reader:tokC@demo"
ADMIN = {"Authorization": "Bearer tokA"}
BOB = {"Authorization": "Bearer tokB"}
CAR = {"Authorization": "Bearer tokC"}
SCOPED_ADMIN = {"Authorization": "Bearer tokD"}
DEMO = {"question": "What was net revenue in Q3 for enterprise customers?", "dataset": "demo"}
SAAS = {"question": "What is the current MRR for enterprise accounts?", "dataset": "demo-saas"}


def test_parse_scopes():
    assert Settings(tokens="a:admin:x,b:reader:y@*,c:analyst:z@demo|demo-saas").parsed_tokens() == [
        ("a", "admin", "x", None), ("b", "reader", "y", None),
        ("c", "analyst", "z", frozenset({"demo", "demo-saas"})),
    ]


@pytest.mark.parametrize("value", [
    "x@", "x@demo|", "x@|demo", "x@demo|demo", "x@*|demo", "x@../demo", "x@a",
    "x@demo@other", "x|y", "x y@demo", "@demo", "tokA@demo",
])
def test_invalid_scope(value):
    with pytest.raises(ValueError, match="CROSSCHECK_TOKENS"):
        Settings(tokens=f"{TOKENS},d:reader:{value}").parsed_tokens()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "0")
    settings = Settings(tokens=TOKENS + ",d:admin:tokD@demo-saas|demo", data_dir=str(tmp_path))
    app = create_app(settings, EventStore(), RunStore(), Warehouse(Path("data/demo"), tmp_path))
    with TestClient(app) as client:
        yield client


def test_dataset_access(client):
    assert client.get("/api/whoami", headers=BOB).json() == {
        "actor": "bob", "role": "analyst", "scopes": ["demo"],
    }
    assert client.get("/api/whoami", headers=SCOPED_ADMIN).json()["scopes"] == ["demo", "demo-saas"]
    assert [d["name"] for d in client.get("/api/datasets", headers=BOB).json()] == ["demo"]
    for headers in (BOB, CAR):
        assert client.get("/api/datasets/demo-saas", headers=headers).status_code == 403
    assert client.get("/api/datasets/demo", headers=CAR).status_code == 200
    assert {d["name"] for d in client.get("/api/datasets", headers=ADMIN).json()} >= {
        "demo", "demo-saas",
    }
    for headers in (BOB, SCOPED_ADMIN):
        response = client.post("/api/datasets", headers=headers)
        assert response.status_code == 403
        assert response.json() == {"detail": "scoped token cannot create datasets"}
        response = client.delete("/api/datasets/demo", headers=headers)
        assert response.status_code == 403
        assert response.json() == {"detail": "scoped token cannot delete datasets"}
    name, files = _csv_upload()
    upload = client.post("/api/datasets", headers=ADMIN, data={"name": name}, files=files)
    assert upload.status_code == 201
    assert client.delete(f"/api/datasets/{name}", headers=ADMIN).status_code == 200


def test_run_access(client):
    client.headers.update(BOB)
    assert client.post("/api/runs", json=DEMO, headers=CAR).status_code == 403
    denied = client.post("/api/runs", json=SAAS)
    assert denied.status_code == 403
    assert denied.json() == {"detail": "dataset is outside this token's scope"}
    run_id = client.post("/api/runs", json=DEMO).json()["run_id"]
    assert _wait_for(client, run_id)["run"]["status"] == "COMPLETED"
    assert client.get(f"/api/runs/{run_id}", headers=CAR).status_code == 200
    demo = client.get(f"/api/runs/{run_id}/receipt", headers=CAR).json()
    key = {"Idempotency-Key": "saas-run"}
    client.headers.update(ADMIN)
    other = client.post("/api/runs", json=SAAS, headers=key).json()["run_id"]
    assert _wait_for(client, other)["run"]["status"] == "COMPLETED"
    url = f"/api/runs/{other}"
    saas = client.get(f"{url}/receipt").json()
    client.headers.update(BOB)
    assert client.post("/api/runs", json=DEMO, headers=key).status_code == 403
    page = client.get("/api/runs?limit=1")
    assert page.headers["X-Total-Count"] == "1"
    assert [row["id"] for row in page.json()] == [run_id]
    assert client.get("/api/runs?offset=1").json() == []
    assert client.get("/api/runs/missing").status_code == 404
    assert client.post(f"{url}/resume").status_code == 403
    client.headers.update(CAR)
    for suffix in ("", "/events", "/events.json", "/receipt", "/training-example"):
        assert client.get(url + suffix).status_code == 403
    assert client.post(f"{url}/verify").status_code == 403
    batch = client.post("/api/verify", json={"receipts": [demo, saas]}).json()
    assert batch["verified"] == 1 and batch["receipts"][0]["ok"] is True
    assert batch["receipts"][1]["checks"] == [{
        "name": "dataset.scope", "ok": False,
        "detail": "dataset 'demo-saas' is outside this token's scope",
    }]
    # Hash-based lookup must not redirect an allowed name to another workspace.
    changed = {**demo, "dataset_sha256": saas["dataset_sha256"]}
    result = client.post("/api/verify", json={"receipt": changed}).json()["receipts"][0]
    assert any(c["name"] == "dataset" and not c["ok"] for c in result["checks"])
