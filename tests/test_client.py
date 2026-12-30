"""The SDK against a real in-process uvicorn server (not a mock)."""

from __future__ import annotations

import io
import socket
import threading
import time
import zipfile
from pathlib import Path

import pytest

from crosscheck.api import create_app
from crosscheck.client import Client, CrosscheckError
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse


@pytest.fixture(scope="module")
def live_url(tmp_path_factory):
    import uvicorn

    warehouse = Warehouse(Path("data/demo"), tmp_path_factory.mktemp("sdk-datasets"))
    app = create_app(
        Settings(allow_local_datasets=True), EventStore(), RunStore(), warehouse
    )

    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 90
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started, "uvicorn did not start"
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)
    app.state.manager.shutdown()


def test_health_and_datasets(live_url):
    with Client(live_url) as cc:
        health = cc.health()
        assert health["ok"] is True
        datasets = cc.datasets()
        assert isinstance(datasets, list)
        assert any(d["name"] == "demo" for d in datasets)
        identity = cc.whoami()
        assert identity["actor"] == identity["role"] == ""


def test_ask_and_verify(live_url):
    with Client(live_url) as cc:
        result = cc.ask("What was net revenue in Q3 for enterprise customers?")
        assert result.status == "COMPLETED"
        assert result.verified is True
        assert result.answer is not None and result.answer["display"] == "$97,653.58"
        assert result.receipt_hash
        assert any(run["id"] == result.run_id for run in cc.runs(limit=50))
        checks = cc.verify(result.run_id)
        assert checks["ok"] is True
        receipt = cc.receipt(result.run_id)
        assert receipt["receipt_hash"] == result.receipt_hash
        assert receipt["rejected_steps"]
        assert cc.verify_receipt(receipt)["ok"] is True
        assert result.assurance == receipt["assurance"]
        assert result.model_mode == receipt["model_mode"]
        assert result.external_truth is False
        assert result.external_truth == receipt["external_truth"]
        assert checks["external_truth"] is False
        report = cc.report(result.run_id)
        assert "Crosscheck audit report" in report and "$97,653.58" in report
        bundle = cc.bundle(result.run_id)
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            assert {"receipt.json", "report.html", "data/orders.csv"} <= set(
                archive.namelist()
            )


def test_comparison_and_batch_verification(live_url):
    with Client(live_url) as cc:
        result = cc.ask("How much did net revenue change from Q2 to Q3 for enterprise customers?")
        assert result.status == "COMPLETED"
        comparison = result.comparison
        assert comparison is not None
        assert comparison["labels"] == ["Q2 2026", "Q3 2026"]
        assert comparison["values"] == pytest.approx([51367.48, 97653.58], abs=0.01)
        assert comparison["delta"] == pytest.approx(46286.10, abs=0.01)
        assert cc.detail(result.run_id)["comparison"] == comparison
        ids = [part["run_id"] for part in comparison["parts"]]
        assert ids == [result.run_id, result.run_id + "-p1"]
        assert [part["id"] for part in result.parts] == ids[1:]
        checks = cc.verify_many([cc.receipt(run_id) for run_id in ids])
        assert checks["ok"] is True
        assert checks["count"] == checks["verified"] == 2
        assert [item["run_id"] for item in checks["receipts"]] == ids


def test_empty_receipt_batch(live_url):
    with Client(live_url) as cc, pytest.raises(ValueError, match="at least one receipt"):
        cc.verify_many([])


def test_refusal_explains_escalation(live_url):
    with Client(live_url) as cc:
        result = cc.ask("What is the CEO's favorite color?")
        assert result.status == "ESCALATED"
        assert result.answer is None
        assert result.escalation and result.escalation["reason"]
        assert result.failure is None


def test_upload_run_and_error_surface(live_url, tmp_path):
    from crosscheck.dataset import demo_dataset

    dataset = demo_dataset()
    files = {}
    for table, rows in dataset.tables.items():
        import csv
        import io

        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        files[f"{table}.csv"] = buffer.getvalue().encode()

    with Client(live_url) as cc:
        info = cc.upload_dataset("sdk-upload", files)
        assert info["name"] == "sdk-upload"
        result = cc.ask("How many orders were there in Q3 for enterprise customers?", "sdk-upload")
        assert result.answer is not None and result.answer["display"] == "55 orders"

        cc.delete_dataset("sdk-upload")
        assert all(d["name"] != "sdk-upload" for d in cc.datasets())

        with pytest.raises(CrosscheckError) as error:
            cc.ask("What was net revenue in Q3?", "does-not-exist")
        assert error.value.status_code == 404


def test_resume_and_stats(live_url):
    with Client(live_url) as cc:
        result = cc.ask("What was net revenue in Q3 for enterprise customers?")
        resumed = cc.resume(result.run_id)
        assert resumed.status == "COMPLETED"
        assert resumed.answer is not None
        assert resumed.answer["display"] == "$97,653.58"
        stats = cc.stats()
        assert stats["runs"]["receipts"] >= 1
        assert stats["process"]["requests"]
