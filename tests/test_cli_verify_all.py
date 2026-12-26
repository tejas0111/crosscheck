import json
import shutil
import sqlite3

import pytest

from crosscheck import cli
from crosscheck.config import Settings
from crosscheck.snapshots import snapshot_dir
from crosscheck.store import RunStore


@pytest.fixture
def audit(tmp_path, monkeypatch):
    db, data = str(tmp_path / "runs.db"), str(tmp_path / "var")
    monkeypatch.setenv("CROSSCHECK_DB", db)
    monkeypatch.setenv("CROSSCHECK_DATA_DIR", data)
    # Settings captures environment defaults at import time.
    settings = Settings(db_path=db, data_dir=data)
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    return settings


@pytest.fixture
def receipts(audit, capsys):
    results = []
    for quarter in (2, 3):
        assert cli.main(["run", f"What was net revenue in Q{quarter}?", "--json"]) == 0
        results.append(json.loads(capsys.readouterr().out))
    return results


def test_verify_all_text_and_json(audit, receipts, capsys):
    assert cli.main(["verify-all", "--db", audit.db_path]) == 0
    out = capsys.readouterr().out
    assert "verified 2/2 stored receipts" in out
    for receipt in receipts:
        assert f"PASS {receipt['run_id']} {receipt['receipt_hash'][:12]} " in out
    assert cli.main(["verify-all", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] and report["total"] == report["verified"] == 2
    assert {r["run_id"] for r in report["receipts"]} == {r["run_id"] for r in receipts}
    for result in report["receipts"]:
        assert {"events.chain-valid", "events_hash"} <= {c["name"] for c in result["checks"]}


def test_verify_all_continues_after_tampering(audit, receipts, capsys):
    changed = receipts[-1]
    changed["answer"]["value"] += 1
    with sqlite3.connect(audit.db_path) as conn:
        conn.execute("UPDATE receipts SET body=? WHERE run_id=?",
                     (json.dumps(changed), changed["run_id"]))
    assert cli.main(["verify-all"]) == 1
    assert f"FAIL {changed['run_id']} seal:" in capsys.readouterr().out
    assert cli.main(["verify-all", "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert not report["ok"] and report["verified"] == 1 and report["total"] == 2


def test_verify_all_skips_unfinished_runs_across_pages(audit, receipts, capsys):
    runs = RunStore(audit.db_path)
    for i in range(100):
        runs.create_run(str(i), "pending", "demo", {})
    assert cli.main(["verify-all", "--json", "--limit", "101"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["skipped"] == 100 and report["verified"] == report["total"] == 1


def test_verify_all_missing_snapshot_requires_explicit_fallback(audit, receipts, capsys):
    sha = receipts[0]["dataset_sha256"]
    shutil.rmtree(snapshot_dir(audit.data_dir, sha))
    assert cli.main(["verify-all"]) == 1
    assert f"dataset snapshot missing for {sha}" in capsys.readouterr().out
    assert cli.main(["verify-all", "--dataset", "data/demo"]) == 0
    assert "verified 2/2" in capsys.readouterr().out


def test_verify_all_empty(audit, capsys):
    assert cli.main(["verify-all"]) == 0
    assert "no stored receipts" in capsys.readouterr().out
