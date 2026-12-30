"""An operator can nominate an uploaded dataset as the independent oracle at runtime."""

from __future__ import annotations

import copy
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.warehouse import Warehouse

ROOT = Path(__file__).resolve().parents[1]
QUESTION = "What was net revenue in Q3 for enterprise customers?"


def _demo_files() -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in (ROOT / "data" / "demo").glob("*.csv")}


def _client(tmp_path: Path) -> tuple[TestClient, Warehouse]:
    warehouse = Warehouse(ROOT / "data" / "demo", tmp_path / "datasets")
    warehouse.save_upload("ledger-extract", _demo_files())
    app = create_app(
        Settings(
            db_path=str(tmp_path / "runs.db"),
            data_dir=str(tmp_path / "var"),
            allow_local_datasets=True,
        ),
        warehouse=warehouse,
    )
    return TestClient(app), warehouse


def _wait(client: TestClient) -> dict:
    response = client.post("/api/runs", json={"question": QUESTION, "dataset": "demo"})
    run_id = response.json()["run_id"]
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        detail = client.get(f"/api/runs/{run_id}").json()
        status = detail["run"]["status"]
        if status in {"COMPLETED", "FAILED"} or (status == "ESCALATED" and detail["escalation"]):
            return detail
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_runtime_oracle_binds_receipts_and_health_reports_it(tmp_path):
    client, warehouse = _client(tmp_path)
    with client:
        assert client.get("/api/oracle").json()["source"] == "none"
        posted = client.post(
            "/api/oracle", json={"dataset": "ledger-extract", "required": True}
        )
        assert posted.status_code == 200, posted.text
        oracle_sha = warehouse.get("ledger-extract").sha256()
        body = posted.json()
        assert body["source"] == "runtime" and body["required"] is True
        assert body["sha256"] == oracle_sha
        health = client.get("/api/health").json()
        assert health["oracle_configured"] is True
        assert health["assurance_policy"] == "required"

        detail = _wait(client)
        assert detail["run"]["status"] == "COMPLETED", detail.get("escalation")
        assert detail["assurance"] == "independent-source"
        run_id = detail["run"]["id"]
        receipt = client.get(f"/api/runs/{run_id}/receipt").json()
        assert receipt["oracle_sha256"] == oracle_sha
        verification = client.post(f"/api/runs/{run_id}/verify").json()
        assert verification["ok"] is True
        checks = {c["name"]: c["ok"] for c in verification["checks"]}
        assert checks["oracle.present"] is True and checks["oracle.source-agrees"] is True

        bundle = client.get(f"/api/runs/{run_id}/bundle")
        assert bundle.status_code == 200, bundle.text
        extracted = tmp_path / "bundle"
        extracted.mkdir()
        (extracted / "bundle.zip").write_bytes(bundle.content)
        with zipfile.ZipFile(extracted / "bundle.zip") as archive:
            names = archive.namelist()
            assert "oracle/orders.csv" in names and "oracle/order_items.csv" in names
            archive.extractall(extracted)
        env = os.environ.copy()
        env["TMPDIR"] = str(tmp_path)
        env["CROSSCHECK_ORACLE_DATASET"] = "oracle"
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "crosscheck.cli",
                "verify",
                "receipt.json",
                "--dataset",
                "data",
            ],
            cwd=extracted,
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert "RECEIPT VERIFIED" in proc.stdout, proc.stdout + proc.stderr
        assert "[PASS] oracle.present" in proc.stdout
        assert "[PASS] oracle.source-agrees" in proc.stdout

        cleared = client.delete("/api/oracle")
        assert cleared.status_code == 200 and cleared.json()["cleared"] is True
        assert client.get("/api/oracle").json()["source"] == "none"
        assert client.get("/api/health").json()["oracle_configured"] is False


def test_runtime_oracle_mismatch_escalates_and_missing_dataset_fails_closed(tmp_path):
    client, warehouse = _client(tmp_path)
    other = copy.deepcopy(demo_dataset())
    other.tables["order_items"].append(
        {
            "item_id": "I-99999",
            "order_id": "O-9999",
            "qty": 2,
            "unit_price": 100.0,
            "product_id": "P",
        }
    )
    other.tables["orders"].append(
        {
            "order_id": "O-9999",
            "segment": "enterprise",
            "created_at": "2026-08-15",
            "status": "completed",
            "region": "NA",
        }
    )
    other_dir = tmp_path / "other"
    other.write_csvs(other_dir)
    warehouse.save_upload(
        "other-extract", {path.name: path.read_bytes() for path in other_dir.glob("*.csv")}
    )
    with client:
        assert client.post("/api/oracle", json={"dataset": "other-extract"}).status_code == 200
        detail = _wait(client)
        assert detail["run"]["status"] == "ESCALATED"
        assert detail["answer"] is None
        assert "oracle" in detail["escalation"]["reason"].lower()
        refusal = client.get(f"/api/runs/{detail['run']['id']}/refusal")
        assert refusal.status_code == 200
        assert "oracle" in refusal.json()["reason"].lower()

        assert client.delete("/api/datasets/other-extract").status_code == 200
        oracle_state = client.get("/api/oracle").json()
        assert oracle_state["source"] == "runtime" and oracle_state["available"] is False
        second = _wait(client)
        assert second["run"]["status"] == "ESCALATED"
        assert "oracle" in second["escalation"]["reason"].lower()


def test_console_exposes_runtime_oracle_controls():
    html = (ROOT / "web" / "console.html").read_text()
    js = (ROOT / "web" / "assets" / "console.js").read_text()
    needles = (
        'id="or-dataset"',
        'id="or-required"',
        'id="or-set"',
        'id="or-clear"',
        'id="or-status"',
    )
    for needle in needles:
        assert needle in html
    assert "/api/oracle" in js
    assert "setOracle" in js and "clearOracle" in js and "refreshOracle" in js
