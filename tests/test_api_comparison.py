import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse

QUESTION = "How much did net revenue change from Q2 to Q3 for enterprise customers?"


@pytest.fixture
def client(tmp_path):
    app = create_app(
        Settings(data_dir=str(tmp_path / "var")),
        EventStore(str(tmp_path / "events.db")),
        RunStore(str(tmp_path / "runs.db")),
        Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    with TestClient(app) as test_client:
        yield test_client
    app.state.manager.shutdown()


def _completed_detail(client, question):
    response = client.post("/api/runs", json={"question": question})
    assert response.status_code == 200
    run_id = response.json()["run_id"]
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        detail = client.get(f"/api/runs/{run_id}").json()
        if detail["run"]["status"] == "COMPLETED" and (
            question != QUESTION or detail["comparison"] is not None
        ):
            return detail
        time.sleep(0.05)
    pytest.fail(f"Run did not finish: {run_id}")


def test_run_detail_links_both_verified_quarters(client):
    detail = _completed_detail(client, QUESTION)
    comparison = detail["comparison"]
    assert comparison["labels"] == ["Q2 2026", "Q3 2026"]
    assert comparison["values"] == pytest.approx([51367.48, 97653.58], abs=0.01)
    assert comparison["delta"] == pytest.approx(46286.10, abs=0.01)
    assert comparison["pct_change"] == pytest.approx(46286.10 / 51367.48 * 100)
    assert [part["label"] for part in comparison["parts"]] == comparison["labels"]
    for part in comparison["parts"]:
        url = f"/api/runs/{part['run_id']}"
        assert part["receipt_hash"] == client.get(url).json()["receipt_hash"]
        assert client.post(f"{url}/verify").json()["ok"] is True


def test_single_quarter_has_no_comparison(client):
    detail = _completed_detail(client, "What was net revenue in Q3 for enterprise customers?")
    assert detail["comparison"] is None


def test_console_offers_and_displays_comparison():
    assert "detail.comparison" in Path("web/assets/console.js").read_text()
    html = Path("web/console.html").read_text()
    assert f'data-q="{QUESTION}"' in html
    assert "compare · Q2→Q3" in html
