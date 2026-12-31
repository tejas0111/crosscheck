from __future__ import annotations

import subprocess  # noqa: F401
import sys

import json

from crosscheck import cli
from crosscheck.config import Settings


def test_cli_run_persists_events_for_verify_and_verify_chain(tmp_path, capsys, monkeypatch):
    db = tmp_path / "runs.db"
    settings = Settings(db_path=str(db), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)

    code = cli.main(
        [
            "run",
            "What was net revenue in Q3 for enterprise customers?",
            "--dataset",
            "data/demo",
            "--json",
        ]
    )
    assert code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert db.is_file()
    assert cli.main(["verify-chain", "--db", str(db)]) == 0

    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt))
    # With --db, the sealed events_hash and stored-receipt checks must pass.
    capsys.readouterr()
    assert (
        cli.main(
            [
                "verify",
                str(receipt_path),
                "--dataset",
                "data/demo",
                "--db",
                str(db),
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "RECEIPT VERIFIED" in output
    assert "assurance: same-snapshot" in output
    assert "model_mode: offline-policy" in output


def test_api_verify_falls_back_to_the_immutable_snapshot(tmp_path):
    """API /verify must honour the same snapshot fallback as the CLI."""
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.dataset import Dataset, demo_dataset
    from crosscheck.events import EventStore
    from crosscheck.orchestrator import Orchestrator
    from crosscheck.snapshots import snapshot_dir
    from crosscheck.store import RunStore

    source = tmp_path / "source"
    demo_dataset(n_orders=50).write_csvs(source)
    dataset = Dataset.load_csvs(source, name="source")
    root = tmp_path / "var"
    settings = Settings(dataset_path=str(source), data_dir=str(root))
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(
        "What was net revenue in Q3 for enterprise customers?", dataset, pace_ms=0
    )
    assert outcome.receipt is not None
    # Overwrite the live dataset with different bytes after the run.
    orders = source / "orders.csv"
    lines = orders.read_text().splitlines()
    lines[1] = lines[1].replace("midmarket", "enterprise")
    orders.write_text("\n".join(lines) + "\n")
    assert snapshot_dir(root, outcome.receipt.dataset_sha256).is_dir()

    app = create_app(settings, events, runs)
    with TestClient(app) as client:
        body = client.post(f"/api/runs/{outcome.run_id}/verify").json()
    app.state.manager.shutdown()
    assert body["ok"] is True, [c for c in body["checks"] if not c["ok"]]


def test_cli_resume_unknown_run(tmp_path, capsys):
    """crosscheck resume run_nonexistent should exit 1 without a traceback."""
    db = str(tmp_path / "resume_test.db")
    code = cli.main(
        [
            "resume",
            "run_nonexistent",
            "--db",
            db,
        ]
    )
    assert code == 1, f"expected exit 1, got {code}"
    # Verify no traceback in stderr
    err = capsys.readouterr().err
    assert "unknown run" in err, f"expected 'unknown run' in stderr, got: {err!r}"
    assert "Traceback" not in err, f"no traceback should appear in stderr, got: {err!r}"


def test_cli_run_question_too_short(tmp_path, capsys):
    """crosscheck run with <8 char question should exit 2 with error."""
    code = cli.main(
        [
            "run",
            "short",
            "--dataset",
            "data/demo",
        ]
    )
    assert code == 2, f"expected exit 2, got {code}"
    err = capsys.readouterr().err
    assert "error: question must be at least 8 characters" in err, f"expected error message in stderr, got: {err!r}"


def test_cli_run_question_at_least_8_chars(tmp_path, capsys):
    """crosscheck run with >=8 char question should succeed (exit 0)."""
    code = cli.main(
        [
            "run",
            "What was net revenue?",
            "--dataset",
            "data/demo",
        ]
    )
    assert code == 0, f"expected exit 0, got {code}"


def test_cli_export_training_without_out_writes_stdout(tmp_path, capsys):
    """crosscheck export-training without --out should write JSONL to stdout."""
    from crosscheck.cli import main
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.orchestrator import Orchestrator
    from crosscheck.dataset import demo_dataset

    tmpdir = str(tmp_path / "export_train")
    import os
    os.makedirs(tmpdir, exist_ok=True)
    db = str(tmp_path / "exp_train.db")

    settings = Settings(db_path=db, data_dir=f"{tmpdir}/var")
    ds = demo_dataset()
    events = EventStore(db)
    runs_store = __import__("crosscheck.store", fromlist=["RunStore"]).RunStore(db)

    question = "What was net revenue in Q3 for enterprise customers?"
    for _ in range(2):
        Orchestrator(settings, events, runs_store).start(question, ds, pace_ms=0)

    # Capture stdout
    out_caps = capsys.readouterr()
    code = main(["export-training", "--db", db, "--limit", "5"])
    assert code == 0, f"expected exit 0, got {code}"
    stdout = capsys.readouterr().out
    # Should have written JSONL to stdout
    assert len(stdout) > 0, "expected JSONL output on stdout"
    # Should be valid JSONL
    for line in stdout.strip().split("\n"):
        row = json.loads(line)
        assert "question" in row


def test_cli_export_training_with_out_writes_file(tmp_path, capsys):
    """crosscheck export-training with --out should write JSONL to the specified file."""
    from crosscheck.cli import main
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.orchestrator import Orchestrator
    from crosscheck.dataset import demo_dataset

    tmpdir = str(tmp_path / "export_train")
    import os
    os.makedirs(tmpdir, exist_ok=True)
    db = str(tmp_path / "exp_train2.db")

    settings = Settings(db_path=db, data_dir=f"{tmpdir}/var")
    ds = demo_dataset()
    events = EventStore(db)
    runs_store = __import__("crosscheck.store", fromlist=["RunStore"]).RunStore(db)

    question = "What was net revenue in Q3 for enterprise customers?"
    for _ in range(2):
        Orchestrator(settings, events, runs_store).start(question, ds, pace_ms=0)

    outfile = str(tmp_path / "training.jsonl")
    code = main(["export-training", "--db", db, "--limit", "5", "--out", outfile])
    assert code == 0, f"expected exit 0, got {code}"
    with open(outfile) as f:
        lines = f.readlines()
    assert len(lines) > 0, "expected JSONL output in file"
    for line in lines:
        row = json.loads(line)
        assert "question" in row
