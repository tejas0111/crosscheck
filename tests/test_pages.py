"""The web surface and the API's error contract.

The link crawl checks these pages over HTTP in the sandbox; this makes them part of
the test suite, together with the 404/422 paths a user poking the API would hit.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse


@pytest.fixture(scope="module")
def client():
    warehouse = Warehouse(Path("data/demo"), Path("/tmp/crosscheck-pages-datasets"))
    app = create_app(
        Settings(allow_local_datasets=True), EventStore(), RunStore(), warehouse
    )
    with TestClient(app) as test_client:
        yield test_client
    app.state.manager.shutdown()


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/console",
        "/runs",
        "/verify",
        "/guide",
        "/guide/concepts",
        "/guide/models",
        "/guide/integrations",
    ],
)
def test_pages_render(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Crosscheck" in response.text


def test_landing_injects_an_absolute_base_url(client):
    html = client.get("/").text
    assert "{{BASE_URL}}" not in html
    assert 'property="og:image" content="http://testserver/assets/og.png"' in html


def test_robots_and_sitemap_use_the_request_host(client):
    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Sitemap: http://testserver/sitemap.xml" in robots.text
    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert "<loc>http://testserver/console</loc>" in sitemap.text
    assert "<loc>http://testserver/demo/</loc>" in sitemap.text
    assert "<loc>http://testserver/verify</loc>" in sitemap.text
    assert client.get("/demo").status_code == 200
    assert client.get("/demo/").status_code == 200


def test_unknown_pages_return_the_designed_404(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert "Not on the docket." in response.text
    assert client.get("/guide/no-such-page").status_code == 404
    assert client.get("/guide/../etc").status_code in {404, 400}
    # API paths stay JSON
    api = client.get("/api/nope")
    assert api.status_code == 404
    assert api.json() == {"detail": "not found"}


def test_missing_run_endpoints_are_404(client):
    assert client.post("/api/runs/run_missing/resume").status_code == 404
    assert client.get("/api/runs/run_missing/events.json").status_code == 404
    assert client.get("/api/runs/run_missing/receipt").status_code == 404
    assert client.get("/api/runs/run_missing/training-example").status_code == 404
    assert client.post("/api/runs/run_missing/verify").status_code == 404
    assert client.get("/api/runs/run_missing/events").status_code == 404


def test_dataset_error_paths(client):
    assert client.delete("/api/datasets/demo").status_code == 422
    assert client.delete("/api/datasets/nope").status_code == 404
    bad = client.post(
        "/api/datasets",
        data={"name": "xx"},
        files=[("files", ("notes.txt", b"hello", "text/plain"))],
    )
    assert bad.status_code == 422
    assert "only .csv" in bad.json()["detail"]


def test_a_second_resume_while_one_is_in_flight_is_a_409(client, monkeypatch):
    # A real run finishes in milliseconds, which raced the resume endpoint. Seed a
    # non-terminal run instead so the in-flight guard is what the test exercises.
    run_id = "run_inflight"
    client.app.state.runs.create_run(run_id, "a question", "demo", {})
    monkeypatch.setattr(client.app.state.manager, "submit_resume", lambda _run_id: False)
    response = client.post(f"/api/runs/{run_id}/resume")
    assert response.status_code == 409
    assert "already resuming" in response.json()["detail"]
