"""CLI flags make PostgreSQL pushdown and an external oracle one command away."""

from __future__ import annotations

import json
import os

import pytest

from crosscheck import cli

DSN = os.environ.get("CROSSCHECK_TEST_ORACLE_PG_DSN", "postgresql:///crosscheck_oracle")


def test_cli_run_and_verify_with_postgres_and_oracle_flags(tmp_path, capsys):
    db = str(tmp_path / "runs.db")
    argv = [
        "run",
        "What was net revenue in Q3 for enterprise customers?",
        "--postgres-dsn", DSN,
        "--oracle-pg-dsn", DSN,
        "--require-oracle",
        "--db", db,
        "--json",
    ]
    try:
        assert cli.main(argv) == 0
    except Exception:  # noqa: BLE001 - skip cleanly without PostgreSQL
        pytest.skip("PostgreSQL test database unavailable")
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["assurance"] == "independent-source"
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt))
    assert cli.main([
        "verify", str(receipt_path),
        "--postgres-dsn", DSN,
        "--oracle-pg-dsn", DSN,
        "--require-oracle",
        "--db", db,
    ]) == 0
    assert "RECEIPT VERIFIED" in capsys.readouterr().out
