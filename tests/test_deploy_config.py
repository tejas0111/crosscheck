"""Deployment config: managed container hosts inject PORT and probe a healthcheck."""

from __future__ import annotations

import json
from pathlib import Path

from crosscheck import cli

ROOT = Path(__file__).resolve().parents[1]


def _capture_serve(monkeypatch):
    captured: dict[str, object] = {}

    def fake_serve(args):
        captured["port"] = args.port
        captured["host"] = args.host
        return 0

    monkeypatch.setattr(cli, "_serve", fake_serve)
    return captured


def test_serve_port_defaults_to_platform_port(monkeypatch):
    captured = _capture_serve(monkeypatch)
    monkeypatch.setenv("PORT", "9123")
    assert cli.main(["serve"]) == 0
    assert captured == {"port": 9123, "host": "0.0.0.0"}
    monkeypatch.delenv("PORT")
    assert cli.main(["serve"]) == 0
    assert captured["port"] == 8000
    monkeypatch.setenv("PORT", "not-a-port")
    assert cli.main(["serve"]) == 0
    assert captured["port"] == 8000


def test_explicit_port_flag_still_wins_over_platform_port(monkeypatch):
    captured = _capture_serve(monkeypatch)
    monkeypatch.setenv("PORT", "9123")
    assert cli.main(["serve", "--port", "8050"]) == 0
    assert captured["port"] == 8050


def test_dockerfile_and_railway_use_platform_port_and_healthcheck():
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "os.environ.get('PORT', '8000')" in dockerfile
    assert '"--port", "8000"' not in dockerfile
    railway = json.loads((ROOT / "railway.json").read_text())
    assert railway["build"]["builder"] == "DOCKERFILE"
    assert railway["deploy"]["healthcheckPath"] == "/api/health"


def test_demo_page_embeds_both_films_and_captions_match_the_video():
    demo = (ROOT / "web/demo.html").read_text()
    assert 'src="/assets/demo.mp4"' in demo
    assert 'src="/assets/walkthrough.mp4"' in demo
    assert 'src="/assets/walkthrough.vtt"' in demo
    assert (ROOT / "web/assets/walkthrough.vtt").read_bytes() == (
        ROOT / "docs/demo/crosscheck-walkthrough.vtt"
    ).read_bytes()
    guide = (ROOT / "web/docs/getting-started.html").read_text()
    assert "Verify a hosted receipt in five minutes" in guide
    assert "api/runs/run_31960e12fefa/bundle" in guide
    deployment = (ROOT / "docs/DEPLOYMENT.md").read_text()
    assert "## Railway" in deployment and "/data" in deployment


def test_health_reports_the_number_of_declared_metric_contracts(tmp_path):
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.config import Settings
    from crosscheck.metric_contracts import declared_metric_names
    from crosscheck.warehouse import Warehouse

    app = create_app(
        Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var")),
        warehouse=Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    with TestClient(app) as client:
        body = client.get("/api/health").json()
    assert body["declared_metrics"] == len(declared_metric_names())
