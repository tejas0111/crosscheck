import json

import pytest

from crosscheck import cli
from crosscheck.config import Settings

SINGLE = "What was net revenue in Q3?"
COMPARISON = "Compare net revenue in Q2 and Q3 for enterprise customers"


@pytest.fixture
def db(tmp_path, monkeypatch):
    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    return settings.db_path


@pytest.fixture
def run(db, tmp_path, capsys):
    def save(question):
        assert cli.main(["run", question, "--json"]) == 0
        path = tmp_path / "receipt.json"
        path.write_text(capsys.readouterr().out)
        return path

    return save


def test_verify_json_single(run, capsys):
    path = run(SINGLE)
    receipt = json.loads(path.read_text())
    assert cli.main(["verify", str(path), "--json"]) == 0
    stdout = capsys.readouterr().out
    assert "RECEIPT VERIFIED" not in stdout
    result = json.loads(stdout)
    assert result["ok"] is True
    for key in ("receipt_hash", "run_id", "assurance", "model_mode", "external_truth"):
        assert result[key] == receipt[key]
    assert isinstance(result["checks"], list) and result["checks"]
    for check in result["checks"]:
        assert set(check) == {"name", "ok", "detail"}
        assert check["ok"] is True


def test_verify_json_tampered(run, capsys):
    path = run(SINGLE)
    receipt = json.loads(path.read_text())
    receipt["answer"]["value"] += 1
    path.write_text(json.dumps(receipt))
    assert cli.main(["verify", str(path), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is False
    assert any(check["ok"] is False for check in result["checks"])


@pytest.mark.parametrize("tampered", [False, True])
def test_verify_json_batch(run, capsys, tampered):
    path = run(COMPARISON)
    receipts = json.loads(path.read_text())
    if tampered:
        receipts[0]["answer"]["value"] += 1
        path.write_text(json.dumps(receipts))
    assert cli.main(["verify", str(path), "--json"]) == (1 if tampered else 0)
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is (not tampered)
    assert result["count"] == len(result["receipts"]) == 2
    assert result["verified"] == (1 if tampered else 2)
    assert [r["ok"] for r in result["receipts"]] == [not tampered, True]
    assert [r["run_id"] for r in result["receipts"]] == [r["run_id"] for r in receipts]


def test_verify_json_db_checks(run, db, capsys):
    path = run(SINGLE)
    assert cli.main(["verify", str(path), "--json", "--db", db]) == 0
    checks = json.loads(capsys.readouterr().out)["checks"]
    assert {"events_hash", "stored"} <= {c["name"] for c in checks if c["ok"]}


def test_verify_default_text(run, capsys):
    assert cli.main(["verify", str(run(SINGLE))]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "RECEIPT VERIFIED"


@pytest.mark.parametrize("text", [None, "", "{", "[]", "[null]", "{}"])
def test_verify_json_bad_input(tmp_path, capsys, text):
    path = tmp_path / "receipt.json"
    if text is not None:
        path.write_text(text)
    assert cli.main(["verify", str(path), "--json"]) == 1
    output = capsys.readouterr()
    assert not output.out
    assert output.err and "Traceback" not in output.err


def test_unsigned_receipt_prints_provenance_advisory(run, capsys):
    path = run(SINGLE)
    assert cli.main(["verify", str(path)]) == 0
    output = capsys.readouterr().out
    assert "NOTE unsigned receipt:" in output
    assert "--db for the event chain" in output
    assert output.splitlines()[-1] == "RECEIPT VERIFIED"
