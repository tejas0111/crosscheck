"""Historical receipts stay re-runnable after the live dataset changes."""

from __future__ import annotations

from crosscheck.config import Settings
from crosscheck.dataset import Dataset, demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.snapshots import load_snapshot, save_snapshot, snapshot_dir
from crosscheck.store import RunStore


def test_snapshot_is_content_addressed_and_replays_a_changed_dataset(tmp_path, monkeypatch):
    dataset = demo_dataset(n_orders=50)
    root = tmp_path / "var"
    saved = save_snapshot(dataset, root)
    assert saved == snapshot_dir(root, dataset.sha256())
    # Writing again is idempotent and produces the same identity.
    assert save_snapshot(dataset, root) == saved

    source = tmp_path / "source"
    dataset.write_csvs(source)
    settings = Settings(dataset_path=str(source), data_dir=str(root))
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(
        "What was net revenue in Q3 for enterprise customers?",
        dataset,
        pace_ms=0,
    )
    assert outcome.receipt is not None

    # The warehouse changes after the receipt was sealed.
    orders = source / "orders.csv"
    lines = orders.read_text().splitlines()
    lines[1] = lines[1].replace("midmarket", "enterprise")
    orders.write_text("\n".join(lines) + "\n")

    # The current dataset can no longer verify the historical receipt...
    changed = Dataset.load_csvs(source)
    assert changed.sha256() != outcome.receipt.dataset_sha256
    assert not all(
        c.ok for c in verify_receipt(outcome.receipt, changed)
    )
    # ...but the immutable snapshot can.
    archival = load_snapshot(root, outcome.receipt.dataset_sha256)
    assert archival is not None
    assert all(c.ok for c in verify_receipt(outcome.receipt, archival))

    # CLI verify falls back to the immutable snapshot automatically.
    import json

    from crosscheck import cli

    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(outcome.receipt.model_dump()))
    monkeypatch.setattr(cli, "Settings", lambda: Settings(data_dir=str(root)))
    assert cli.main(["verify", str(receipt_path), "--dataset", str(source)]) == 0


def test_missing_snapshot_returns_none(tmp_path):
    assert load_snapshot(tmp_path, "0" * 64) is None
