import json
import os

import pytest

from crosscheck import cli
from crosscheck.config import Settings

COMPARISON = "Compare net revenue in Q2 and Q3 for enterprise customers"
RANKING = "Which segment had the highest net revenue in Q3?"


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSCHECK_DB", str(tmp_path / "runs.db"))
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", str(tmp_path / "var"))
    # Settings captures its environment defaults at import time.
    settings = Settings(
        db_path=os.environ["CROSSCHECK_DB"], data_dir=os.environ["CROSSCHECK_DATA_DIR"]
    )
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    return settings.db_path


@pytest.mark.parametrize(("question", "count"), [(COMPARISON, 2), (RANKING, 3)])
def test_verify_multipart_run_json(question, count, db, tmp_path, capsys):
    assert cli.main(["run", question, "--json"]) == 0
    stdout = capsys.readouterr().out
    receipts = json.loads(stdout)
    assert isinstance(receipts, list) and len(receipts) == count
    path = tmp_path / "receipts.json"
    path.write_text(stdout)
    assert cli.main(["verify", str(path), "--db", db]) == 0
    lines = capsys.readouterr().out.splitlines()
    for i, receipt in enumerate(receipts, 1):
        assert f"receipt {i}/{count} {receipt['run_id']}" in lines
    assert lines[-1] == f"RECEIPT VERIFIED ({count}/{count} receipts)"


def test_verify_continues_after_tampered_receipt(db, tmp_path, capsys):
    assert cli.main(["run", COMPARISON, "--json"]) == 0
    receipts = json.loads(capsys.readouterr().out)
    receipts[0]["answer"]["value"] += 1
    path = tmp_path / "receipts.json"
    path.write_text(json.dumps(receipts))
    assert cli.main(["verify", str(path), "--db", db]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert f"receipt 2/2 {receipts[1]['run_id']}" in lines
    assert lines[-1] == "RECEIPT INVALID (1/2 receipts verified)"


def test_verify_single_receipt(db, tmp_path, capsys):
    assert cli.main(["run", "What was net revenue in Q3?", "--json"]) == 0
    path = tmp_path / "receipt.json"
    path.write_text(capsys.readouterr().out)
    assert cli.main(["verify", str(path), "--db", db]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "RECEIPT VERIFIED"


@pytest.mark.parametrize(("text", "message"), [
    ("[]", "empty"), ("[null]", "object"), ("{", "JSON"), (None, "receipt.json"),
])
def test_verify_bad_input(text, message, tmp_path, capsys):
    path = tmp_path / "receipt.json"
    if text is not None:
        path.write_text(text)
    assert cli.main(["verify", str(path)]) == 1
    assert message in capsys.readouterr().err
