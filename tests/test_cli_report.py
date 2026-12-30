"""CLI audit report renders a stored sealed receipt to HTML."""

from __future__ import annotations

import json

from crosscheck import cli
from crosscheck.config import Settings


def test_cli_report_writes_escaped_html_audit_report(tmp_path, capsys, monkeypatch):
    db = tmp_path / "runs.db"
    settings = Settings(db_path=str(db), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert (
        cli.main(
            [
                "run",
                "What was net revenue in Q3 for enterprise customers?",
                "--dataset",
                "data/demo",
                "--db",
                str(db),
                "--json",
            ]
        )
        == 0
    )
    receipt = json.loads(capsys.readouterr().out)
    run_id = receipt["run_id"]
    out = tmp_path / "report.html"
    assert cli.main(["report", run_id, "--db", str(db), "--out", str(out)]) == 0
    html = out.read_text()
    assert "Crosscheck audit report" in html
    assert "What was net revenue in Q3 for enterprise customers?" in html
    assert "97,653.58" in html
    assert "crosscheck verify receipt.json --dataset data" in html

    capsys.readouterr()
    assert cli.main(["report", run_id, "--db", str(db)]) == 0
    assert "Crosscheck audit report" in capsys.readouterr().out
    assert cli.main(["report", "run_missing", "--db", str(db)]) == 1
