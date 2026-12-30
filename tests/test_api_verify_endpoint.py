"""Verify portable receipts against an API with no history of their runs."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse


@pytest.fixture(scope="module")
def receipts(tmp_path_factory):
    settings = Settings(data_dir=str(tmp_path_factory.mktemp("issuer")))
    issuer = Orchestrator(settings, EventStore(), RunStore())
    result = []
    for _ in range(2):
        run = issuer.start("What was net revenue in Q3 for enterprise customers?", demo_dataset())
        assert run.receipt is not None
        result.append(run.receipt.model_dump())
    return result


@pytest.fixture
def client(tmp_path, monkeypatch, request):
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "0")
    settings = Settings(data_dir=str(tmp_path), **getattr(request, "param", {}))
    app = create_app(settings, EventStore(), RunStore(), Warehouse(Path("data/demo"), tmp_path))
    with TestClient(app) as client:
        yield client


def test_verify_without_run(client, receipts):
    receipt = receipts[0]
    response = client.post("/api/verify", json={"receipt": receipt})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True and body["count"] == body["verified"] == 1
    result, = body["receipts"]
    for field in ("receipt_hash", "run_id", "assurance", "model_mode", "external_truth"):
        assert result[field] == receipt[field]
    assert result["ok"] is True and result["checks"]
    assert all(check["ok"] for check in result["checks"])
    assert result["provenance_checked"] is False  # portable verify has no event log


def test_verify_batch(client, receipts):
    response = client.post("/api/verify", json={"receipts": receipts})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True and body["count"] == body["verified"] == 2
    assert [r["run_id"] for r in body["receipts"]] == [r["run_id"] for r in receipts]


def test_tampered_answer(client, receipts):
    receipt = receipts[0]
    changed = {**receipt, "answer": {**receipt["answer"], "value": 1}}
    response = client.post("/api/verify", json={"receipt": changed})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False and body["verified"] == 0
    assert any(not c["ok"] for c in body["receipts"][0]["checks"])


@pytest.mark.parametrize("name", ["demo", "missing"])
def test_unknown_digest_keeps_other_results(client, receipts, name):
    unknown = {**receipts[0], "dataset": name, "dataset_sha256": "0" * 64}
    response = client.post("/api/verify", json={"receipts": [unknown, receipts[1]]})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False and body["count"] == 2 and body["verified"] == 1
    bad, good = body["receipts"]
    assert not bad["ok"] and good["ok"]
    assert any(c["name"] == "dataset" and not c["ok"] and c["detail"] for c in bad["checks"])


def test_invalid_payloads(client, receipts):
    for payload in ({}, {"receipts": []}, {"receipt": {}}, {"receipts": [None]},
                    {"receipt": receipts[0], "receipts": receipts}):
        assert client.post("/api/verify", json=payload).status_code == 422


@pytest.mark.parametrize("client", [
    {"api_token": "admin", "read_token": "test"},
    {"tokens": "alice:reader:test"},
    {"tokens": "bob:analyst:test"},
], indirect=True)
def test_read_only_verification(client, receipts):
    payload = {"receipt": receipts[0]}
    assert client.post("/api/verify", json=payload).status_code == 401
    response = client.post("/api/verify", json=payload, headers={"Authorization": "Bearer test"})
    assert response.status_code == 200 and response.json()["ok"] is True


def test_post_api_verify_accepts_bare_receipt_body(client, receipts):
    response = client.post("/api/verify", json=receipts[0])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True and body["count"] == 1 and body["verified"] == 1
