"""Historical receipts stay re-runnable after the live dataset changes."""

from __future__ import annotations

from crosscheck.config import Settings
from crosscheck.dataset import Dataset, demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.snapshots import (
    load_snapshot,
    prune_snapshots,
    save_snapshot,
    snapshot_dir,
)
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


def test_prune_snapshots_bounds_retention_and_protects_active(tmp_path):
    import time

    root = tmp_path / "var"
    shas = []
    for n in range(12):
        ds = demo_dataset(n_orders=20 + n)
        save_snapshot(ds, root)
        shas.append(ds.sha256())
        time.sleep(0.01)
    protected = {shas[0]}  # an older dataset still referenced by a live receipt
    removed = prune_snapshots(root, keep=3, protect=protected)
    remaining = {p.name for p in (root / "snapshots").iterdir()}
    assert removed == len(shas) - 3 - 1
    assert remaining == set(shas[-3:]) | protected


def test_starting_a_run_prunes_old_snapshots(tmp_path):
    root = tmp_path / "var"
    for n in range(12):
        save_snapshot(demo_dataset(n_orders=20 + n), root)
    assert len(list((root / "snapshots").iterdir())) == 12

    source = tmp_path / "source"
    ds = demo_dataset(n_orders=50)
    ds.write_csvs(source)
    settings = Settings(dataset_path=str(source), data_dir=str(root))
    Orchestrator(settings, EventStore(), RunStore()).start(
        "What was net revenue in Q3 for enterprise customers?", ds, pace_ms=0
    )
    assert len(list((root / "snapshots").iterdir())) <= 11
    assert load_snapshot(root, ds.sha256()) is not None


def test_receipt_referenced_snapshots_are_never_pruned(tmp_path):
    """A stored receipt's dataset must remain re-runnable after newer runs."""
    root = tmp_path / "var"
    events, runs = EventStore(), RunStore()
    settings = Settings(data_dir=str(root))
    question = "What was net revenue in Q3 for enterprise customers?"
    receipts = []
    for n in range(12):
        ds = demo_dataset(n_orders=20 + n)
        outcome = Orchestrator(settings, events, runs).start(question, ds, pace_ms=0)
        assert outcome.receipt is not None
        receipts.append(outcome.receipt)
    assert runs.referenced_dataset_hashes() == {r.dataset_sha256 for r in receipts}
    for receipt in receipts:
        archival = load_snapshot(root, receipt.dataset_sha256)
        assert archival is not None, receipt.dataset_sha256
        assert all(c.ok for c in verify_receipt(receipt, archival))


def test_missing_snapshot_returns_none(tmp_path):
    assert load_snapshot(tmp_path, "0" * 64) is None


def test_concurrent_save_snapshot_is_race_free(tmp_path, monkeypatch):
    """Every concurrent writer of one dataset must leave a valid snapshot."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from crosscheck.dataset import Dataset

    dataset = demo_dataset(n_orders=40)
    root = tmp_path / "var"
    original = Dataset.write_csvs
    gate = threading.Barrier(4)

    def slow_write(self, path):
        gate.wait(timeout=5)
        return original(self, path)

    monkeypatch.setattr(Dataset, "write_csvs", slow_write)
    with ThreadPoolExecutor(max_workers=4) as pool:
        paths = list(pool.map(lambda _: save_snapshot(dataset, root), range(4)))
    assert len(set(paths)) == 1
    restored = load_snapshot(root, dataset.sha256())
    assert restored is not None and restored.sha256() == dataset.sha256()
    assert not list((root / "snapshots").glob("*.tmp"))
