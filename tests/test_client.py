"""The SDK against a real in-process uvicorn server (not a mock)."""

from __future__ import annotations

import socket
import threading
import time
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
    deadline = time.time() + 20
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
        assert any(d["name"] == "demo" for d in cc.datasets())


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
