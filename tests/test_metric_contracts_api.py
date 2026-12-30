"""Self-serve metric contracts + CSV upload: declare, upload, ask, verify."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.metrics import custom_metric, unregister_metric

TICKETS_CSV = (
    b"ticket_id,segment,created_at,status,hours,region\n"
    b"T-1,enterprise,2026-07-05,open,3.0,NA\n"
    b"T-2,enterprise,2026-08-05,open,5.0,NA\n"
    b"T-3,smb,2026-07-05,closed,2.0,EMEA\n"
)

CONTRACT = {
    "metrics": [
        {
            "name": "open_tickets_api",
            "label": "Open tickets",
            "unit": "tickets",
            "requires": ["tickets"],
            "filter_table": "tickets",
            "first_pass_sql": "SELECT COUNT(*) AS value FROM tickets WHERE {filters}",
            "independent": {"table": "tickets", "op": "count"},
            "keywords": ["open tickets"],
            "statuses": ["open", "closed"],
        }
    ]
}


@pytest.fixture
def app_client(tmp_path):
    settings = Settings(
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "state"),
        allow_local_datasets=True,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        yield client, tmp_path
    app.state.manager.shutdown()
    unregister_metric("open_tickets_api")


def test_contract_then_upload_then_run_and_verify(app_client):
    client, tmp_path = app_client
    registered = client.post("/api/metrics/contracts", json=CONTRACT)
    assert registered.status_code == 201, registered.text
    body = registered.json()
    assert body["registered"] == ["open_tickets_api"]
    assert any(
        item["name"] == "open_tickets_api" and item["requires"] == ["tickets"]
        for item in body["metrics"]
    )
    assert (tmp_path / "state" / "metric_contracts.json").is_file()

    upload = client.post(
        "/api/datasets",
        data={"name": "support-live"},
        files=[("files", ("tickets.csv", TICKETS_CSV, "text/csv"))],
    )
    assert upload.status_code == 201, upload.text
    assert "open_tickets_api" in upload.json()["metrics"]

    page = client.get("/api/datasets").json()
    declared = next(item for item in page if item["name"] == "support-live")
    assert "open_tickets_api" in declared["metrics"]

    started = client.post(
        "/api/runs",
        json={
            "question": "How many open tickets in Q3 for enterprise customers?",
            "dataset": "support-live",
        },
    )
    assert started.status_code == 200, started.text
    run_id = started.json()["run_id"]
    deadline = time.monotonic() + 30
    detail: dict = {}
    while time.monotonic() < deadline:
        detail = client.get(f"/api/runs/{run_id}").json()
        if detail["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
            break
        time.sleep(0.05)
    assert detail["run"]["status"] == "COMPLETED", detail
    assert detail["answer"]["value"] == 2.0
    assert detail["answer"]["confidence"] == "verified"
    verified = client.post(f"/api/runs/{run_id}/verify").json()
    assert verified["ok"] is True, verified
    # Deleting the uploaded dataset must not break verification of its stored run:
    # re-execution falls back to the immutable snapshot saved at run start.
    assert client.delete("/api/datasets/support-live").status_code == 200
    after_delete = client.post(f"/api/runs/{run_id}/verify").json()
    assert after_delete["ok"] is True, after_delete

    # A self-contained bundle lets an auditor re-verify without this workspace:
    # receipt + sealed CSV snapshot + declared metric contract + README.
    import io
    import os
    import subprocess
    import sys
    import zipfile

    bundle = client.get(f"/api/runs/{run_id}/bundle")
    assert bundle.status_code == 200, bundle.text
    assert bundle.headers["content-type"] == "application/zip"
    archive = zipfile.ZipFile(io.BytesIO(bundle.content))
    names = set(archive.namelist())
    assert {
        "receipt.json", "data/tickets.csv", "metric_contracts.json", "README.txt",
        "report.html",
    } <= names
    extracted = tmp_path / "bundle-check"
    archive.extractall(extracted)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("CROSSCHECK_")
    }
    env["CROSSCHECK_METRIC_CONTRACTS"] = str(extracted / "metric_contracts.json")
    verify = subprocess.run(
        [sys.executable, "-m", "crosscheck.cli", "verify", "receipt.json", "--dataset", "data"],
        cwd=extracted,
        env=env,
        capture_output=True,
        text=True,
    )
    assert verify.returncode == 0, verify.stdout + verify.stderr
    assert "RECEIPT VERIFIED" in verify.stdout

    report = client.get(f"/api/runs/{run_id}/report")
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("text/html")
    assert "Crosscheck audit report" in report.text
    assert "CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json" in report.text
    assert "report.html" in archive.read("README.txt").decode()


def test_saved_contract_reloads_on_restart(app_client):
    client, tmp_path = app_client
    assert client.post("/api/metrics/contracts", json=CONTRACT).status_code == 201
    assert (tmp_path / "state" / "metric_contracts.json").is_file()
    unregister_metric("open_tickets_api")
    assert custom_metric("open_tickets_api") is None
    app = create_app(
        Settings(
            db_path=str(tmp_path / "runs2.db"),
            data_dir=str(tmp_path / "state"),
            allow_local_datasets=True,
        )
    )
    try:
        assert custom_metric("open_tickets_api") is not None
        with TestClient(app) as second:
            catalog = second.get("/api/metrics/contracts").json()["metrics"]
            assert any(item["name"] == "open_tickets_api" for item in catalog)
    finally:
        app.state.manager.shutdown()


def test_invalid_contract_is_422_and_not_saved(app_client):
    client, tmp_path = app_client
    bad = {"metrics": [{**CONTRACT["metrics"][0], "first_pass_sql": "DELETE FROM tickets"}]}
    response = client.post("/api/metrics/contracts", json=bad)
    assert response.status_code == 422
    assert "forbidden" in response.json()["detail"]
    assert not (tmp_path / "state" / "metric_contracts.json").exists()


def test_contract_registration_is_gated_without_token_or_local_flag(tmp_path):
    app = create_app(
        Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "state"))
    )
    try:
        with TestClient(app) as client:
            response = client.post("/api/metrics/contracts", json=CONTRACT)
            assert response.status_code == 403
            assert "metric-contract" in response.json()["detail"]
            assert custom_metric("open_tickets_api") is None
    finally:
        app.state.manager.shutdown()


def test_prompts_carry_declared_metric_catalog_and_filter_rules():
    from crosscheck.llm.prompts import analyst_system, planner_system
    from crosscheck.metrics import metric_catalog_entry

    entry = metric_catalog_entry("revenue") | {
        "name": "live_deals",
        "label": "Live deals",
        "unit": "deals",
        "keywords": ["live deals"],
        "statuses": ["open", "won"],
        "custom": True,
    }
    planner = planner_system(
        "deals(deal_id, segment, created_at, status)",
        ("live_deals",),
        2026,
        None,
        [entry],
    )
    assert "live deals" in planner and "live_deals" in planner
    assert "start and end" in planner and "Never use 'quarter'" in planner
    analyst = analyst_system("deals(deal_id)", "live_deals", entry)
    assert "Declared metric live_deals" in analyst and "Live deals" in analyst
    assert "never add a status" in analyst
    # A real declared contract exposes its SQL semantics (aggregation/tables) to the model.
    from crosscheck.metric_contracts import register_contracts

    contract = {
        "name": "prompt_widgets",
        "requires": ["widgets"],
        "filter_table": "widgets",
        "first_pass_sql": "SELECT COUNT(*) AS value FROM widgets WHERE {filters}",
        "independent": {"table": "widgets", "op": "count"},
        "keywords": ["prompt widgets"],
    }
    try:
        register_contracts({"metrics": [contract]})
        custom_entry = metric_catalog_entry("prompt_widgets")
        assert "SELECT COUNT(*) AS value FROM widgets" in custom_entry["sql_example"]
        prompt = analyst_system(
            "widgets(widget_id, segment, created_at)", "prompt_widgets", custom_entry
        )
        assert "SELECT COUNT(*) AS value FROM widgets" in prompt
    finally:
        from crosscheck.metrics import unregister_metric

        unregister_metric("prompt_widgets")


def test_conflicting_contract_post_is_atomic(app_client):
    client, _ = app_client
    assert client.post("/api/metrics/contracts", json=CONTRACT).status_code == 201
    alpha = CONTRACT["metrics"][0]
    beta = {**alpha, "name": "atomic_beta", "keywords": ["atomic beta"]}
    conflict = {**alpha, "label": "Changed definition"}
    rejected = client.post("/api/metrics/contracts", json={"metrics": [beta, conflict]})
    assert rejected.status_code == 422
    assert custom_metric("atomic_beta") is None
    names = [m["name"] for m in client.get("/api/metrics/contracts").json()["metrics"]]
    assert "atomic_beta" not in names
    # Duplicate metric names inside one payload are also rejected without registration.
    gamma = {**alpha, "name": "atomic_gamma", "keywords": ["atomic gamma"]}
    duplicate = client.post(
        "/api/metrics/contracts",
        json={"metrics": [gamma, {**gamma, "label": "Other"}]},
    )
    assert duplicate.status_code == 422
    assert custom_metric("atomic_gamma") is None
    unregister_metric("open_tickets_api")


def test_runtime_contracts_load_in_cli_helper_and_mcp_server(app_client):
    client, tmp_path = app_client
    assert client.post("/api/metrics/contracts", json=CONTRACT).status_code == 201
    unregister_metric("open_tickets_api")
    assert custom_metric("open_tickets_api") is None
    settings = Settings(
        db_path=str(tmp_path / "mcp.db"),
        data_dir=str(tmp_path / "state"),
    )
    from crosscheck.mcp import MCPServer
    from crosscheck.metric_contracts import load_configured_contracts

    assert "open_tickets_api" in load_configured_contracts(settings)
    assert custom_metric("open_tickets_api") is not None
    unregister_metric("open_tickets_api")
    MCPServer(settings)
    assert custom_metric("open_tickets_api") is not None
    unregister_metric("open_tickets_api")


def test_duplicate_upload_requires_explicit_overwrite(app_client):
    client, _ = app_client
    assert client.post("/api/metrics/contracts", json=CONTRACT).status_code == 201
    first = client.post(
        "/api/datasets",
        data={"name": "dup-live"},
        files=[("files", ("tickets.csv", TICKETS_CSV, "text/csv"))],
    )
    assert first.status_code == 201
    duplicate = client.post(
        "/api/datasets",
        data={"name": "dup-live"},
        files=[("files", ("tickets.csv", TICKETS_CSV, "text/csv"))],
    )
    assert duplicate.status_code == 409
    assert "overwrite=true" in duplicate.json()["detail"]
    replaced = client.post(
        "/api/datasets",
        data={"name": "dup-live", "overwrite": "true"},
        files=[("files", ("tickets.csv", TICKETS_CSV, "text/csv"))],
    )
    assert replaced.status_code == 201
