"""Regression checks for edge cases at Crosscheck's public interfaces."""

import csv
import json
import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from test_api import _wait_for
from test_mcp_multipart import COMPARISON, ask
from test_token_scopes import ADMIN, BOB, CAR, DEMO, SAAS, TOKENS

from crosscheck import cli
from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.mcp import MCPServer
from crosscheck.orchestrator import Orchestrator
from crosscheck.warehouse import MAX_UPLOAD_BYTES


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "0")
    config = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"),
                      tokens=TOKENS, metric_contracts="")
    monkeypatch.setattr(cli, "Settings", lambda: config)
    return config


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), headers=ADMIN) as api:
        yield api


def start(client, payload=DEMO, **kwargs):
    response = client.post("/api/runs", json=payload, **kwargs)
    assert response.status_code == 200, response.text
    run_id = response.json()["run_id"]
    return f"/api/runs/{run_id}", _wait_for(client, run_id)


def test_role_matrix(client):
    key = {"Idempotency-Key": "other"}
    allowed, _ = start(client, headers=BOB)
    other, _ = start(client, SAAS, headers=key)
    receipt = client.get(other + "/receipt").json()
    for role in (BOB, CAR):
        client.headers.update(role)
        for suffix in ("", "/events", "/events.json", "/receipt", "/training-example"):
            assert client.get(other + suffix).status_code == 403
            assert client.get(allowed + suffix).status_code == 200
        for suffix in ("/verify", "/resume"):
            assert client.post(other + suffix).status_code == 403
        assert client.post(allowed + "/verify").json()["ok"]
        assert client.post(allowed + "/resume").status_code == (409 if role == BOB else 403)
        assert client.post("/api/runs", json=SAAS).status_code == 403
        assert client.post("/api/runs", json=DEMO, headers=key).status_code == 403
        page = client.get("/api/runs")
        assert page.headers["X-Total-Count"] == "1"
        assert [r["id"] for r in page.json()] == [allowed.split("/")[-1]]
        assert [d["name"] for d in client.get("/api/datasets").json()] == ["demo"]
        assert client.get("/api/datasets/demo-saas").status_code == 403
        assert client.delete("/api/datasets/demo").status_code == 403
        assert client.post("/api/datasets").status_code == 403
        batch = client.post("/api/verify", json={"receipt": receipt}).json()
        assert not batch["ok"] and batch["verified"] == 0
        assert batch["receipts"][0]["checks"][0]["name"] == "dataset.scope"


def test_authentication_errors(client):
    client.headers.clear()
    for value in (None, "Basic abc", "Bearer", "Bearer invalid"):
        headers = {"Authorization": value} if value else {}
        assert client.get("/api/runs", headers=headers).status_code == 401
        assert client.post("/api/verify", headers=headers).status_code == 401


def test_mixed_receipt_checks(client):
    url, _ = start(client)
    r = client.get(url + "/receipt").json()
    changed = [
        {**r, "answer": {**r["answer"], "value": 0}},
        {**r, "steps": [{**r["steps"][0], "method": "unknown"}, *r["steps"][1:]]},
        {**r, "rulings": [{**r["rulings"][0], "critique": "changed"}, *r["rulings"][1:]]},
        {**r, "events_hash": "0" * 64},
        {**r, "dataset_sha256": "0" * 64},
    ]
    batch = [r, *changed, {**r, "derived": {"note": "extra"}}]
    body = client.post("/api/verify", json={"receipts": batch}).json()
    assert not body["ok"] and body["verified"] == 2
    assert [item["ok"] for item in body["receipts"]] == [True, *([False] * 5), True]


def test_invalid_verify_body(client):
    for body in (b"", b"{", b'{"receipts":[]}', b'{"receipt":"' + b"x" * 1_000_000 + b'"}'):
        response = client.post(
            "/api/verify", content=body, headers={"Content-Type": "application/json"}
        )
        assert response.status_code in (400, 413, 422)


def test_contract_required_for_replay(tmp_path, monkeypatch, client):
    monkeypatch.setenv("CROSSCHECK_DB", str(tmp_path / "issuer.db"))
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", str(tmp_path / "issuer"))
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "0")
    contracts = "config/metrics.example.json"

    def invoke(command, arg, config):
        return subprocess.run(
            [sys.executable, "-m", "crosscheck.cli", command, arg, "--json", "--dataset",
             "data/tickets-demo"], text=True, capture_output=True,
            env={**os.environ, "CROSSCHECK_METRIC_CONTRACTS": config},
        )

    issued = invoke("run", "How many open tickets in Q3 for enterprise customers?", contracts)
    assert issued.returncode == 0, issued.stderr
    url, _ = start(client)
    normal = client.get(url + "/receipt").json()
    batch = client.post("/api/verify", json={"receipts": [json.loads(issued.stdout), normal]})
    assert [row["ok"] for row in batch.json()["receipts"]] == [False, True]
    path = tmp_path / "receipt.json"
    path.write_text(issued.stdout)
    for config, expected in (("", False), (contracts, True)):
        replay = invoke("verify", str(path), config)
        assert replay.returncode == (0 if expected else 1), replay.stderr
        assert json.loads(replay.stdout)["ok"] is expected


def test_question_boundaries(client):
    for q in ("", "x" * 501, "Q3 " * 10000):
        assert client.post("/api/runs", json={"question": q}).status_code == 422
    for q in ("What was   net revenue\t in Q3??", "é漢字\x00\n🙂 revenue?", " " * 8,
              "What was net revenue for SELECT customers?", "x" * 500):
        url, detail = start(client, {"question": q})
        if detail["run"]["status"] == "COMPLETED":
            assert client.post(url + "/verify").json()["ok"]
        else:
            assert detail["run"]["status"] == "ESCALATED" and detail["answer"] is None


@pytest.mark.parametrize("files", [
    [("orders.csv", b"id\n1"), ("orders.pq", b"bad")], [("orders.csv", b"")],
    [("orders.csv", b"\xff")], [("orders.parquet", b"invalid")], [(".orders.csv", b"id\n1")],
    [("a/orders.csv", b"id\n1"), ("b/orders.csv", b"id\n2")],
    [("orders.csv", b"id\n" + b"1" * (csv.field_size_limit() + 1))],
    [("orders.csv", b"id\r1\r")],
], ids=["duplicate-stem", "empty", "encoding", "parquet", "dot", "basename", "field", "cr"])
def test_bad_upload(client, files):
    result = client.post(
        "/api/datasets", data={"name": "broken"}, files=[("files", f) for f in files]
    )
    assert result.status_code == 422 and result.json()["detail"]
    assert client.get("/api/datasets/broken").status_code == 404


def test_api_docs_is_self_hosted_and_not_a_blocked_cdn_page(client):
    response = client.get("/api/docs")
    assert response.status_code == 200
    assert 'lang="en"' in response.text and "viewport" in response.text
    assert "/assets/api-docs.js" in response.text
    assert "cdn.jsdelivr" not in response.text
    assert client.get("/api/openapi.json").status_code == 200


def test_upload_limit(client):
    response = client.post("/api/datasets", data={"name": "large"},
                           files={"files": ("orders.csv", b"x" * (MAX_UPLOAD_BYTES + 1))})
    assert response.status_code == 422 and "limit" in response.json()["detail"]


def test_upload_limit_applies_across_multiple_files(client):
    half = b"x" * (MAX_UPLOAD_BYTES // 2 + 1)
    response = client.post(
        "/api/datasets",
        data={"name": "large-multi"},
        files=[("files", ("a.csv", half)), ("files", ("b.csv", half))],
    )
    assert response.status_code == 422 and "limit" in response.json()["detail"]
    assert client.get("/api/datasets/large-multi").status_code == 404


@pytest.mark.parametrize("command", ["run", "verify"])
def test_explicit_missing_dataset(settings, tmp_path, capsys, command):
    arg = DEMO["question"]
    if command == "verify":
        assert cli.main(["run", arg, "--json"]) == 0
        path = tmp_path / "receipt.json"
        path.write_text(capsys.readouterr().out)
        arg = str(path)
    missing = str(tmp_path / "missing")
    assert cli.main([command, arg, "--dataset", missing, "--json"]) == 2
    out = capsys.readouterr()
    assert missing in out.err and not out.out


def test_incomplete_comparison(client, settings, monkeypatch):
    def refuse(self, sub_question, dataset, **kwargs):
        return self.start("Revenue for a made-up segment?", dataset, run_id=kwargs["run_id"])

    monkeypatch.setattr(Orchestrator, "start_part", refuse)
    url, first = start(client, {"question": COMPARISON})
    assert first["receipt_hash"]
    second = _wait_for(client, first["run"]["id"] + "-p1")
    assert second["run"]["status"] == "ESCALATED"
    assert client.get(url).json()["comparison"] is None
    payload = ask(MCPServer(settings), COMPARISON)
    assert payload["status"] == "ESCALATED" and len(payload["parts"]) == 2
    assert payload["answer"] is payload["comparison"] is None


def test_period_labels(settings):
    server = MCPServer(settings)
    for q in ("Monthly trend of net revenue", "Compare net revenue in Q2 and Q2",
              "Compare net revenue in Q2 and ?", "Compare net revenue for smb and smb in Q2"):
        result = ask(server, q)
        assert result["status"] == "ESCALATED" and result["answer"] is None
    comparison = ask(server, COMPARISON.replace("Q2 to Q3", "Q4 to Q1"))["comparison"]
    assert comparison["labels"] == ["Q4 2026", "Q1 2026"]
    assert comparison["delta"] == pytest.approx(comparison["values"][1] - comparison["values"][0])
