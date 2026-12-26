"""Plain installs use DuckDB without an extra or an environment opt-in."""

import tomllib
from pathlib import Path

from crosscheck import cli
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset


def test_duckdb_is_core_and_keeps_legacy_extra():
    manifest = Path(__file__).resolve().parents[1] / "pyproject.toml"
    project = tomllib.loads(manifest.read_text())["project"]
    assert any(dep.startswith("duckdb") for dep in project["dependencies"])
    assert "duckdb" in project["optional-dependencies"]


def test_default_warehouse_and_opt_out(tmp_path, monkeypatch):
    monkeypatch.delenv("CROSSCHECK_AUTO_DUCKDB", raising=False)
    settings = Settings(data_dir=str(tmp_path))
    dataset = demo_dataset()
    path = settings.ensure_duckdb(dataset).duckdb_path
    assert path and Path(path).is_file()

    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "0")
    assert settings.ensure_duckdb(dataset).duckdb_path == ""


def test_cli_uses_duckdb_by_default(tmp_path, monkeypatch, capfd):
    monkeypatch.delenv("CROSSCHECK_AUTO_DUCKDB", raising=False)
    monkeypatch.chdir(tmp_path)
    question = "What was net revenue in Q3 for enterprise customers?"
    assert cli.main(["run", question, "--db", str(tmp_path / "runs.db"), "--json"]) == 0
    assert "backend: duckdb" in capfd.readouterr().err
