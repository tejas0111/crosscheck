"""Workspace namespacing isolates SQLite state and the state directory per name."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck import cli
from crosscheck.api import create_app
from crosscheck.config import Settings, scope_data_dir, scope_db_path, validate_workspace
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.store import RunStore

QUESTION = "What was net revenue in Q3 for enterprise customers?"
ROOT = Path(__file__).resolve().parents[1]
INVALID_WORKSPACES = [
    "../escape",
    "a/b",
    "a\\b",
    "..",
    ".",
    "a b",
    " alpha",
    "alpha ",
    "alpha\nbeta",
    "alpha\x00beta",
    "alpha.beta",
    "   ",
    "a" * 65,
    None,
]


def _wait_for(client: TestClient, run_id: str) -> dict:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        response = client.get(f"/api/runs/{run_id}")
        if response.status_code == 200:
            record = response.json()
            if record["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
                return record
        time.sleep(0.05)
    raise AssertionError(f"run {run_id} did not finish")


def _demo_upload_files() -> list[tuple[str, tuple[str, bytes, str]]]:
    return [
        ("files", (path.name, path.read_bytes(), "text/csv"))
        for path in sorted((ROOT / "data" / "demo").glob("*.csv"))
    ]


def test_validate_workspace_and_scoped_paths(tmp_path):
    assert validate_workspace("") == ""
    assert validate_workspace("team-1_A") == "team-1_A"
    assert scope_db_path("runs.db", "") == "runs.db"
    assert scope_db_path("runs.db", "alpha") == "runs.db_alpha"
    assert scope_data_dir(tmp_path / "var", "") == tmp_path / "var"
    assert scope_data_dir(tmp_path / "var", "alpha") == (
        tmp_path / "var" / "workspaces" / "alpha"
    )

    for bad in INVALID_WORKSPACES:
        with pytest.raises(ValueError, match="invalid workspace"):
            Settings(workspace=bad)
        with pytest.raises(ValueError, match="invalid workspace"):
            EventStore(":memory:", workspace=bad)
        with pytest.raises(ValueError, match="invalid workspace"):
            RunStore(":memory:", workspace=bad)
        with pytest.raises(ValueError, match="invalid workspace"):
            scope_db_path("runs.db", bad)
        with pytest.raises(ValueError, match="invalid workspace"):
            scope_data_dir(tmp_path, bad)

    settings = Settings(
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "var"),
        workspace="alpha",
    )
    assert settings.workspace == "alpha"
    assert settings.workspace_db_path == str(tmp_path / "runs.db_alpha")
    assert settings.workspace_data_dir == tmp_path / "var" / "workspaces" / "alpha"
    default = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    assert default.workspace == ""
    assert default.workspace_db_path == str(tmp_path / "runs.db")
    assert default.workspace_data_dir == tmp_path / "var"
    # Existing path traversal is rejected before anything touches the filesystem.
    with pytest.raises(ValueError, match="invalid workspace"):
        Settings(workspace="../outside")


def test_default_workspace_keeps_flat_layout(tmp_path):
    app = create_app(
        Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    )
    try:
        assert app.state.settings.workspace == ""
        assert app.state.events.path == str(tmp_path / "runs.db")
        assert app.state.runs.path == str(tmp_path / "runs.db")
        assert app.state.warehouse.runtime_dir == tmp_path / "var" / "datasets"
        assert not (tmp_path / "var" / "workspaces").exists()
    finally:
        app.state.manager.shutdown()


def test_invalid_workspace_rejected_by_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "Settings",
        lambda: Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var")),
    )
    for bad in ("../escape", "a/b", "a b", "a" * 65):
        assert cli.main(["list", "--workspace", bad]) == 2
        assert "invalid workspace" in capsys.readouterr().err
    assert not (tmp_path / "outside").exists()
    assert not (tmp_path / "escape").exists()

    monkeypatch.setenv("CROSSCHECK_WORKSPACE", "../env-escape")
    assert cli.main(["list"]) == 2
    assert "invalid workspace" in capsys.readouterr().err
    assert not (tmp_path / "env-escape").exists()


def test_memory_workspace_is_deterministic_shared_and_isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    settings = Settings(
        db_path=":memory:", data_dir=str(tmp_path / "var"), workspace="alpha"
    )
    expected = "file:crosscheck-mem-alpha?mode=memory&cache=shared"
    assert settings.workspace_db_path == expected
    assert settings.workspace_db_path == settings.workspace_db_path
    assert scope_db_path(":memory:", "alpha") == expected
    assert scope_db_path(":memory:", "beta") != expected

    alpha = EventStore(":memory:", workspace="alpha")
    alpha_runs = RunStore(":memory:", workspace="alpha")
    beta = EventStore(":memory:", workspace="beta")
    beta_runs = RunStore(":memory:", workspace="beta")
    alpha_peer = EventStore(":memory:", workspace="alpha")
    try:
        assert list(tmp_path.iterdir()) == []
        assert alpha.path == alpha_runs.path == alpha_peer.path == expected
        assert beta.path == beta_runs.path != alpha.path
        alpha.append("run_1", "run.created", "test", {"question": QUESTION})
        # A separate store for the same workspace shares the in-memory database.
        assert len(alpha_peer.read("run_1")) == 1
        assert beta.read("run_1") == []
        alpha_runs.create_run("run_1", QUESTION, "demo", {})
        assert alpha_runs.get_run("run_1") is not None
        assert beta_runs.get_run("run_1") is None
        assert not list(tmp_path.iterdir())
    finally:
        alpha.close()
        alpha_peer.close()
        beta.close()
        alpha_runs.close()
        beta_runs.close()

    # create_app resolves events and runs through the same deterministic path.
    app = create_app(settings)
    try:
        assert app.state.events.path == expected
        assert app.state.runs.path == expected
        assert app.state.events.path == app.state.runs.path
        assert not any(p.is_file() for p in tmp_path.iterdir())
    finally:
        app.state.manager.shutdown()


def test_scope_db_path_handles_sqlite_uris_and_compact_memory(tmp_path, monkeypatch):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    monkeypatch.chdir(cwd)

    special = scope_db_path("file::memory:?cache=shared", "alpha")
    assert special == "file:crosscheck-mem-alpha?mode=memory&cache=shared"
    assert special == scope_db_path("file::memory:?cache=shared", "alpha")
    assert special != scope_db_path("file::memory:?cache=shared", "beta")
    named = scope_db_path("file:memdb?mode=memory&cache=shared", "alpha")
    assert named == "file:memdb_alpha?mode=memory&cache=shared"
    db_uri = f"file:{store_dir / 'audit.db'}?mode=rwc"
    assert scope_db_path(db_uri, "alpha") == (
        f"file:{store_dir / 'audit.db'}_alpha?mode=rwc"
    )

    special_store = EventStore("file::memory:?cache=shared", workspace="alpha")
    named_store = EventStore("file:memdb?mode=memory&cache=shared", workspace="alpha")
    uri_store = EventStore(db_uri, workspace="alpha")
    try:
        assert special_store.path == special
        assert named_store.path == named
        assert uri_store.path == scope_db_path(db_uri, "alpha")
        assert list(cwd.iterdir()) == []
        assert (store_dir / "audit.db_alpha").is_file()
        assert not (store_dir / "audit.db").exists()
    finally:
        special_store.close()
        named_store.close()
        uri_store.close()

    from crosscheck.store import compact_database

    result = compact_database(special)
    assert result == {"before": 0, "after": 0, "reclaimed": 0}
    assert list(cwd.iterdir()) == []


def test_cli_compact_memory_workspace_creates_no_cwd_files(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CROSSCHECK_WORKSPACE", raising=False)
    monkeypatch.setattr(
        cli,
        "Settings",
        lambda: Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var")),
    )
    assert cli.main(["compact", "--db", ":memory:", "--workspace", "alpha"]) == 0
    assert "compacted file:crosscheck-mem-alpha" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_file_store_workspace_namespacing_and_isolation(tmp_path):
    db = tmp_path / "runs.db"
    alpha_events = EventStore(str(db), workspace="alpha")
    alpha_runs = RunStore(str(db), workspace="alpha")
    beta_runs = RunStore(str(db), workspace="beta")
    default_runs = RunStore(str(db))
    try:
        assert alpha_events.path == f"{db}_alpha"
        assert alpha_runs.path == f"{db}_alpha"
        assert beta_runs.path == f"{db}_beta"
        assert default_runs.path == str(db)
        assert Path(f"{db}_alpha").is_file()
        assert Path(f"{db}_beta").is_file()
        assert db.is_file()
        alpha_events.append("run_a", "run.created", "test", {"question": QUESTION})
        alpha_runs.create_run("run_a", QUESTION, "demo", {})
        assert alpha_events.read("run_a")
        assert beta_runs.get_run("run_a") is None
        assert default_runs.get_run("run_a") is None
    finally:
        alpha_events.close()
        alpha_runs.close()
        beta_runs.close()
        default_runs.close()


def test_api_runs_and_uploads_are_workspace_isolated(tmp_path):
    base = dict(
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "var"),
        allow_local_datasets=True,
        metric_contracts="",
    )
    app_alpha = create_app(Settings(**base, workspace="alpha"))
    app_beta = create_app(Settings(**base, workspace="beta"))
    try:
        with TestClient(app_alpha) as alpha, TestClient(app_beta) as beta:
            upload = alpha.post(
                "/api/datasets",
                data={"name": "alpha-only"},
                files=_demo_upload_files(),
            )
            assert upload.status_code == 201, upload.text
            assert alpha.get("/api/datasets/alpha-only").status_code == 200
            assert beta.get("/api/datasets/alpha-only").status_code == 404
            assert "alpha-only" not in {d["name"] for d in beta.get("/api/datasets").json()}
            assert (
                tmp_path / "var" / "workspaces" / "alpha" / "datasets" / "alpha-only"
            ).is_dir()
            assert not (
                tmp_path / "var" / "workspaces" / "beta" / "datasets" / "alpha-only"
            ).exists()

            started = alpha.post("/api/runs", json={"question": QUESTION})
            assert started.status_code == 200, started.text
            run_id = started.json()["run_id"]
            detail = _wait_for(alpha, run_id)
            assert detail["run"]["status"] == "COMPLETED"

            assert [r["id"] for r in alpha.get("/api/runs").json()] == [run_id]
            assert beta.get("/api/runs").json() == []
            assert beta.get("/api/runs").headers["X-Total-Count"] == "0"
            assert beta.get(f"/api/runs/{run_id}").status_code == 404
            assert beta.get(f"/api/runs/{run_id}/receipt").status_code == 404

        assert (tmp_path / "runs.db_alpha").is_file()
        assert (tmp_path / "runs.db_beta").is_file()
        assert not (tmp_path / "runs.db").exists()
        alpha_root = tmp_path / "var" / "workspaces" / "alpha"
        beta_root = tmp_path / "var" / "workspaces" / "beta"
        assert any((alpha_root / "snapshots").iterdir())
        assert not (beta_root / "snapshots").exists() or not any(
            (beta_root / "snapshots").iterdir()
        )
        assert (alpha_root / "duckdb").is_dir()
        assert not (beta_root / "duckdb").exists() or not any(
            (beta_root / "duckdb").iterdir()
        )
    finally:
        app_alpha.state.manager.shutdown()
        app_beta.state.manager.shutdown()


def test_api_control_totals_oracle_and_contracts_are_workspace_isolated(tmp_path):
    from crosscheck.metric_contracts import _LOADED_SIGNATURES, _RAW_CONTRACTS
    from crosscheck.metrics import unregister_metric

    base = dict(
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "var"),
        allow_local_datasets=True,
        metric_contracts="",
        reconciliation_path="",
    )
    settings_alpha = Settings(**base, workspace="alpha")
    settings_beta = Settings(**base, workspace="beta")
    app_alpha = create_app(settings_alpha)
    app_beta = create_app(settings_beta)
    metric_name = "workspace_only_metric"
    contract = {
        "metrics": [
            {
                "name": metric_name,
                "label": "Workspace only",
                "unit": "tickets",
                "requires": ["tickets"],
                "filter_table": "tickets",
                "first_pass_sql": "SELECT COUNT(*) AS value FROM tickets WHERE {filters}",
                "independent": {"table": "tickets", "op": "count"},
                "keywords": ["workspace tickets"],
            }
        ]
    }
    try:
        with TestClient(app_alpha) as alpha, TestClient(app_beta) as beta:
            # Runtime oracle: nominate an uploaded dataset in alpha only.
            upload = alpha.post(
                "/api/datasets",
                data={"name": "alpha-oracle"},
                files=_demo_upload_files(),
            )
            assert upload.status_code == 201, upload.text
            saved_oracle = alpha.post(
                "/api/oracle", json={"dataset": "alpha-oracle", "required": True}
            )
            assert saved_oracle.status_code == 200, saved_oracle.text
            assert beta.get("/api/oracle").json()["source"] == "none"
            assert beta.post(
                "/api/oracle", json={"dataset": "alpha-oracle", "required": True}
            ).status_code == 404
            alpha_root = tmp_path / "var" / "workspaces" / "alpha"
            beta_root = tmp_path / "var" / "workspaces" / "beta"
            assert (alpha_root / "oracle.json").is_file()
            assert not (beta_root / "oracle.json").exists()

            # Runtime control totals live in the workspace state directory only.
            sha = demo_dataset().sha256()
            control = {
                "dataset_sha256": sha,
                "metric": "revenue",
                "filters": {
                    "segment": "enterprise",
                    "start": "2026-07-01",
                    "end": "2026-09-30",
                },
                "expected": 97653.58,
                "label": "workspace test total",
            }
            saved_total = alpha.post("/api/reconciliation/totals", json=control)
            assert saved_total.status_code == 201, saved_total.text
            assert (alpha_root / "reconciliation.json").is_file()
            assert not (beta_root / "reconciliation.json").exists()
            assert alpha.get("/api/reconciliation/totals").json()["totals"]
            assert beta.get("/api/reconciliation/totals").json()["totals"] == []
            assert settings_alpha.reconciliation_totals()
            assert settings_beta.reconciliation_totals() == {}

            # Metric contracts persist to the workspace file, not the shared root.
            registered = alpha.post("/api/metrics/contracts", json=contract)
            assert registered.status_code == 201, registered.text
            assert (alpha_root / "metric_contracts.json").is_file()
            assert not (beta_root / "metric_contracts.json").exists()
            assert not (tmp_path / "var" / "metric_contracts.json").exists()
            assert not (tmp_path / "var" / "oracle.json").exists()
            assert not (tmp_path / "var" / "reconciliation.json").exists()
    finally:
        unregister_metric(metric_name)
        _LOADED_SIGNATURES.pop(metric_name, None)
        _RAW_CONTRACTS.pop(metric_name, None)
        app_alpha.state.manager.shutdown()
        app_beta.state.manager.shutdown()


def test_cli_workspace_run_list_verify_and_commands(tmp_path, monkeypatch, capsys):
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)

    assert (
        cli.main(
            [
                "run",
                QUESTION,
                "--dataset",
                "data/demo",
                "--workspace",
                "alpha",
                "--json",
            ]
        )
        == 0
    )
    receipt = json.loads(capsys.readouterr().out)
    run_id = receipt["run_id"]
    assert (tmp_path / "runs.db_alpha").is_file()
    assert not (tmp_path / "runs.db").exists()
    assert (tmp_path / "var" / "workspaces" / "alpha" / "snapshots").is_dir()
    assert not (tmp_path / "var" / "workspaces" / "beta").exists()

    # list/show/report/verify-chain/verify-all on another workspace cannot see alpha.
    assert cli.main(["list", "--workspace", "beta"]) == 0
    assert run_id not in capsys.readouterr().out
    assert cli.main(["show", run_id, "--workspace", "beta"]) == 1
    assert "unknown run" in capsys.readouterr().err
    assert cli.main(["report", run_id, "--workspace", "beta"]) == 1
    capsys.readouterr()
    assert (
        cli.main(
            ["verify-chain", "--workspace", "alpha", "--db", str(tmp_path / "runs.db")]
        )
        == 0
    )
    assert "CHAIN OK" in capsys.readouterr().out
    assert cli.main(["verify-all", "--workspace", "beta", "--db", str(tmp_path / "runs.db")]) == 0
    assert "no stored receipts" in capsys.readouterr().out
    assert cli.main(["verify-all", "--workspace", "alpha", "--db", str(tmp_path / "runs.db")]) == 0
    assert "verified 1/1 stored receipts" in capsys.readouterr().out

    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt))
    assert (
        cli.main(
            [
                "verify",
                str(receipt_path),
                "--dataset",
                "data/demo",
                "--db",
                str(tmp_path / "runs.db"),
                "--workspace",
                "beta",
            ]
        )
        == 1
    )
    assert "no events for run" in capsys.readouterr().out
    assert (
        cli.main(
            [
                "verify",
                str(receipt_path),
                "--dataset",
                "data/demo",
                "--db",
                str(tmp_path / "runs.db"),
                "--workspace",
                "alpha",
            ]
        )
        == 0
    )
    assert "RECEIPT VERIFIED" in capsys.readouterr().out

    report_out = tmp_path / "report.html"
    assert (
        cli.main(
            ["report", run_id, "--workspace", "alpha", "--out", str(report_out)]
        )
        == 0
    )
    assert "Crosscheck audit report" in report_out.read_text()
    capsys.readouterr()
    assert cli.main(["show", run_id, "--workspace", "alpha"]) == 0
    assert "transcript" in capsys.readouterr().out
    training_out = tmp_path / "training.jsonl"
    assert (
        cli.main(
            [
                "export-training",
                "--workspace",
                "alpha",
                "--out",
                str(training_out),
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert cli.main(["prune", "--workspace", "alpha", "--keep", "5", "--dry-run"]) == 0
    assert "would be deleted" in capsys.readouterr().out
    assert cli.main(["compact", "--workspace", "alpha"]) == 0
    assert "compacted" in capsys.readouterr().out
    # resume parses --workspace; exercise the parser and delegate to a stubbed resume.
    from crosscheck.models import RunStatus
    from crosscheck.orchestrator import Orchestrator, RunOutcome

    seen: list[str] = []

    def fake_resume(self, run_id, actor=None):
        seen.append(run_id)
        return RunOutcome(run_id=run_id, status=RunStatus.ESCALATED)

    monkeypatch.setattr(Orchestrator, "resume", fake_resume)
    code = cli.main(
        ["resume", "run_missing", "--workspace", "alpha", "--dataset", "data/demo"]
    )
    assert code == 2
    assert seen == ["run_missing"]
    assert "unrecognized arguments" not in capsys.readouterr().err

def test_cli_workspace_flag_overrides_env_including_reset(tmp_path, monkeypatch, capsys):
    db = tmp_path / "runs.db"
    monkeypatch.setattr(
        cli,
        "Settings",
        lambda: Settings(db_path=str(db), data_dir=str(tmp_path / "var")),
    )
    monkeypatch.setenv("CROSSCHECK_WORKSPACE", "../invalid")
    assert cli.main(["list", "-w", "alpha"]) == 0
    assert os.environ["CROSSCHECK_WORKSPACE"] == "../invalid"
    assert (tmp_path / "runs.db_alpha").is_file()
    assert not db.exists()
    capsys.readouterr()

    monkeypatch.setenv("CROSSCHECK_WORKSPACE", "alpha")
    assert cli.main(["list", "-w", ""]) == 0
    assert (tmp_path / "runs.db").is_file()
    assert os.environ["CROSSCHECK_WORKSPACE"] == "alpha"
    capsys.readouterr()

    # Omitted flag still validates an invalid env value; invalid flag also fails.
    monkeypatch.setenv("CROSSCHECK_WORKSPACE", "../invalid")
    assert cli.main(["list"]) == 2
    assert "invalid workspace" in capsys.readouterr().err
    assert cli.main(["list", "-w", "bad/x"]) == 2
    assert "invalid workspace" in capsys.readouterr().err


def test_cli_resume_opens_workspace_database_and_state(tmp_path, monkeypatch, capsys):
    db = tmp_path / "runs.db"
    settings = Settings(db_path=str(db), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    from crosscheck.models import RunStatus
    from crosscheck.orchestrator import Orchestrator, RunOutcome

    seeded_events = EventStore(str(db), workspace="alpha")
    seeded_runs = RunStore(str(db), workspace="alpha")
    seeded_events.append("run_resume", "run.created", "test", {"question": QUESTION})
    seeded_runs.create_run("run_resume", QUESTION, "demo", {})
    seeded_events.close()
    seeded_runs.close()

    seen: dict[str, object] = {}

    def fake_resume(self, run_id, actor=None):
        seen["run"] = self.runs.get_run(run_id)
        seen["event_path"] = self.events.path
        seen["run_path"] = self.runs.path
        seen["runtime_dir"] = self.warehouse.runtime_dir
        return RunOutcome(run_id=run_id, status=RunStatus.ESCALATED)

    monkeypatch.setattr(Orchestrator, "resume", fake_resume)
    code = cli.main(
        ["resume", "run_resume", "--workspace", "alpha", "--dataset", "data/demo"]
    )
    assert code == 2
    assert seen["run"] is not None
    assert seen["event_path"] == f"{db}_alpha"
    assert seen["run_path"] == f"{db}_alpha"
    assert seen["runtime_dir"] == tmp_path / "var" / "workspaces" / "alpha" / "datasets"
    assert RunStore(str(db)).get_run("run_resume") is None
    capsys.readouterr()


def test_cli_serve_and_mcp_workspace_flags(tmp_path, monkeypatch):
    db = tmp_path / "runs.db"
    monkeypatch.setattr(
        cli,
        "Settings",
        lambda: Settings(db_path=str(db), data_dir=str(tmp_path / "var")),
    )
    monkeypatch.delenv("CROSSCHECK_WORKSPACE", raising=False)
    captured: dict[str, object] = {}

    def fake_uvicorn_run(app, **kwargs):
        captured["app"] = app

    import uvicorn

    monkeypatch.setattr(uvicorn, "run", fake_uvicorn_run)
    assert cli.main(["serve", "--workspace", "alpha"]) == 0
    app = captured["app"]
    try:
        assert app.state.settings.workspace == "alpha"
        assert app.state.events.path == f"{db}_alpha"
        assert app.state.runs.path == f"{db}_alpha"
        assert app.state.warehouse.runtime_dir == (
            tmp_path / "var" / "workspaces" / "alpha" / "datasets"
        )
    finally:
        app.state.manager.shutdown()

    from crosscheck import mcp

    def fake_mcp_serve(settings):
        captured["mcp_settings"] = settings
        return 0

    monkeypatch.setattr(mcp, "serve", fake_mcp_serve)
    assert cli.main(["mcp", "--workspace", "beta"]) == 0
    mcp_settings = captured["mcp_settings"]
    assert mcp_settings.workspace == "beta"
    assert mcp_settings.workspace_db_path == f"{db}_beta"
    assert mcp_settings.workspace_data_dir == tmp_path / "var" / "workspaces" / "beta"


def test_cli_benchmark_accepts_and_validates_workspace(tmp_path, monkeypatch, capsys):
    import crosscheck.benchmark as benchmark

    monkeypatch.setattr(
        cli,
        "Settings",
        lambda: Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var")),
    )
    monkeypatch.setenv("CROSSCHECK_WORKSPACE", "../invalid")
    captured: dict[str, object] = {}

    def fake_benchmark_main(argv):
        captured["argv"] = argv
        captured["env_workspace"] = os.environ.get("CROSSCHECK_WORKSPACE")
        return 0

    monkeypatch.setattr(benchmark, "main", fake_benchmark_main)
    assert cli.main(["benchmark", "--workspace", "alpha", "--orders", "5"]) == 0
    assert captured["env_workspace"] == "alpha"
    assert "--orders" in captured["argv"]
    assert cli.main(["benchmark", "--workspace", "bad/x"]) == 2
    assert "invalid workspace" in capsys.readouterr().err
    assert os.environ["CROSSCHECK_WORKSPACE"] == "../invalid"


def test_scope_db_path_isolates_sqlite_uri_fragments(tmp_path):
    """SQLite URI fragments (#anchor) must be scoped to the path component only,
    so different workspaces open distinct databases."""
    from src.crosscheck.config import scope_db_path

    alpha = scope_db_path("file:runs.db#anchor", "alpha")
    beta = scope_db_path("file:runs.db#anchor", "beta")
    assert "runs.db_alpha#anchor" in alpha
    assert "runs.db_beta#anchor" in beta
    assert alpha != beta
    # Fragments are preserved in the output
    assert "#anchor" in alpha and "#anchor" in beta


def test_event_store_uri_fragment_isolation(tmp_path, monkeypatch):
    """EventStore with fragment URIs and different workspaces isolates data."""
    from src.crosscheck.events import EventStore

    monkeypatch.chdir(tmp_path)
    # Different workspaces with fragment URIs should produce distinct paths
    alpha_ev = EventStore("file:runs.db#alpha", workspace="alpha")
    beta_ev = EventStore("file:runs.db#alpha", workspace="beta")
    assert alpha_ev.path != beta_ev.path
    # Alpha can write, beta cannot read
    alpha_ev.append("frag_run", "run.created", "test", {"question": "Q?"})
    assert len(beta_ev.read("frag_run")) == 0
    assert len(alpha_ev.read("frag_run")) == 1
    alpha_ev.close()
    beta_ev.close()


def test_compact_database_memory_uri_fragment_no_cwd(tmp_path, monkeypatch, capsys):
    """compact_database with :memory: URI and workspace creates no cwd files."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CROSSCHECK_WORKSPACE", raising=False)
    monkeypatch.setattr(
        cli,
        "Settings",
        lambda: Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var")),
    )
    # Memory URI with workspace should not create files
    assert cli.main(["compact", "--db", ":memory:", "--workspace", "alpha"]) == 0
    assert "compacted file:crosscheck-mem-alpha" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
