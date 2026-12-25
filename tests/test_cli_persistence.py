"""CLI runs persist their event log so receipts and chains are verifiable later."""

from __future__ import annotations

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
