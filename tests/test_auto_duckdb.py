"""Automatic DuckDB pushdown: same dataset identity, real columnar execution."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from crosscheck import cli
from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.duckdb_backend import DuckDBBackend
from crosscheck.duckdb_export import write_duckdb
from crosscheck.models import Receipt
from crosscheck.receipts import verify_receipt

pytest.importorskip("duckdb")

QUESTION = "What was net revenue in Q3 for enterprise customers?"


def test_write_duckdb_preserves_canonical_identity(tmp_path):
    dataset = demo_dataset()
    path = write_duckdb(dataset, tmp_path / "warehouse.duckdb")
    with DuckDBBackend(path) as backend:
        assert backend.snapshot().sha256() == dataset.sha256()


def test_ensure_duckdb_caches_by_hash_and_respects_opt_out(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "1")
    dataset = demo_dataset()
    settings = Settings(data_dir=str(tmp_path / "var"))
    first = settings.ensure_duckdb(dataset)
    assert first.duckdb_path
    assert (tmp_path / "var" / "duckdb" / f"{dataset.sha256()}.duckdb").is_file()
    assert settings.ensure_duckdb(dataset) == first
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "0")
    assert settings.ensure_duckdb(dataset) == settings


def test_cli_auto_duckdb_and_sqlite_produce_identical_verified_receipts(
    tmp_path, capsys, monkeypatch
):
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "1")
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", str(tmp_path / "var"))
    dataset = demo_dataset()
    receipts = {}
    for label, extra in (("auto", []), ("sqlite", ["--sqlite"])):
        db = str(tmp_path / f"{label}.db")
        assert cli.main(["run", QUESTION, "--db", db, "--json", *extra]) == 0
        captured = capsys.readouterr()
        assert "backend:" not in captured.err  # --json keeps stderr clean too
        receipt = Receipt.model_validate(json.loads(captured.out))
        assert all(c.ok for c in verify_receipt(receipt, dataset))
        receipts[label] = receipt
    assert receipts["auto"].answer.value == receipts["sqlite"].answer.value
    assert receipts["auto"].dataset_sha256 == receipts["sqlite"].dataset_sha256


def test_benchmark_cli_measures_and_verifies_both_backends(tmp_path, capsys):
    out = tmp_path / "report.json"
    assert cli.main([
        "benchmark", "--orders", "620", "--out", str(out),
        "--duckdb-path", str(tmp_path / "bench.duckdb"),
    ]) == 0
    report = json.loads(out.read_text())
    assert {r["mode"] for r in report["results"]} == {"sqlite", "duckdb"}
    assert all(r["receipt_verified"] and r["run_ms"] > 0 and r["peak_rss_mb"] > 0
               for r in report["results"])
    assert len({r["answer"] for r in report["results"]}) == 1


def test_api_health_reports_automatic_duckdb(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "1")
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", str(tmp_path / "var"))

    settings = Settings(
        db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var")
    )
    with TestClient(create_app(settings)) as client:
        body = client.get("/api/health").json()
    assert body["warehouse_backend"] == "duckdb"


def test_api_auto_duckdb_uses_each_datasets_own_warehouse(tmp_path, monkeypatch):
    import time

    from fastapi.testclient import TestClient

    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "1")
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", str(tmp_path / "var"))
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/api/runs",
            json={
                "question": "What is the current MRR for enterprise accounts?",
                "dataset": "demo-saas",
                "pace_ms": 0,
            },
        )
        assert response.status_code == 200
        run_id = response.json()["run_id"]
        deadline = time.monotonic() + 90
        detail = {}
        while time.monotonic() < deadline:
            detail = client.get(f"/api/runs/{run_id}").json()
            if detail["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
                break
            time.sleep(0.05)
        assert detail["run"]["status"] == "COMPLETED", detail.get("failure")
        assert detail["answer"]["value"] == pytest.approx(44004.82, abs=0.01)
        verified = client.post(f"/api/runs/{run_id}/verify").json()
        assert verified["ok"] is True


def test_two_first_runs_on_a_fresh_data_dir_both_finish(tmp_path, monkeypatch):
    """Regression: two workers racing to build the same DuckDB cache used to hang CREATED."""
    import time
    from pathlib import Path

    from crosscheck.events import EventStore
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "1")
    settings = Settings(data_dir=str(tmp_path / "fresh-var"))
    app = create_app(
        settings,
        EventStore(),
        RunStore(),
        Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    with TestClient(app) as client:
        ids = [
            client.post("/api/runs", json={"question": QUESTION}).json()["run_id"]
            for _ in range(2)
        ]
        deadline = time.monotonic() + 90
        statuses: dict[str, str] = {}
        while time.monotonic() < deadline:
            statuses = {
                run_id: client.get(f"/api/runs/{run_id}").json()["run"]["status"]
                for run_id in ids
            }
            if all(status in {"COMPLETED", "ESCALATED", "FAILED"} for status in statuses.values()):
                break
            time.sleep(0.05)
        assert statuses == {run_id: "COMPLETED" for run_id in ids}
    app.state.manager.shutdown()
