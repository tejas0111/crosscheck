import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse

QUESTION = "What was the monthly trend of net revenue in 2026 for enterprise customers?"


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
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        response = client.get(f"/api/runs/{run_id}")
        assert response.status_code == 200
        detail = response.json()
        assert "series" in detail
        status = detail["run"]["status"]
        assert status not in {"FAILED", "ESCALATED"}, detail
        if status == "COMPLETED" and (question != QUESTION or detail["series"] is not None):
            return detail
        time.sleep(0.1)
    pytest.fail(f"Run did not finish: {run_id}")


def test_run_detail_links_verified_months(client):
    series = _completed_detail(client, QUESTION)["series"]
    assert series["frequency"] == "month"
    assert str(series["year"]) == "2026"
    points = series["points"]
    assert [p["month"] for p in points] == [f"2026-{m:02d}" for m in range(1, 13)]
    for point in points:
        assert point["receipt_hash"]
        part = client.get(f"/api/runs/{point['run_id']}").json()
        assert point["receipt_hash"] == part["receipt_hash"]
    first, last = points[0]["value"], points[-1]["value"]
    assert series["first"] == first
    assert series["last"] == last
    assert series["change"] == pytest.approx(last - first)
    assert series["pct_change"] == pytest.approx((last - first) / first * 100)
    assert series["direction"] in {"up", "down", "flat"}


def test_single_run_has_no_series(client):
    detail = _completed_detail(client, "What was net revenue in Q3 for enterprise customers?")
    assert detail["series"] is None


def test_console_offers_and_displays_series():
    js = Path("web/assets/console.js").read_text()
    assert "renderSeries(detail.series)" in js
    html = Path("web/console.html").read_text()
    assert f'data-q="{QUESTION}"' in html
    assert "monthly trend · 2026" in html
