"""Content-addressed dataset snapshots for re-runnable historical receipts.

A receipt binds `dataset_sha256`, but a live warehouse changes over time. Saving
an immutable CSV copy under `var/snapshots/<sha256>/` at run start lets anyone
re-verify an old receipt against the exact bytes it certified.
"""

from __future__ import annotations

import os
import shutil
import uuid
from pathlib import Path

from .dataset import Dataset


def snapshot_dir(root: str | Path, sha: str) -> Path:
    return Path(root) / "snapshots" / sha


def save_snapshot(dataset: Dataset, root: str | Path) -> Path:
    """Write an idempotent, content-addressed snapshot; return its directory."""
    sha = dataset.sha256()
    target = snapshot_dir(root, sha)
    if target.is_dir() and any(target.glob("*.csv")):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    # Unique staging per writer: concurrent runs of the same dataset must never
    # write into (and rename away) each other's half-written directory.
    staging = target.with_name(f".{target.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    dataset.write_csvs(staging)
    try:
        os.rename(staging, target)
    except OSError:
        shutil.rmtree(staging, ignore_errors=True)
        # Another writer may have created the identical content-addressed snapshot.
        if not (target.is_dir() and any(target.glob("*.csv"))):
            raise
    return target


def prune_snapshots(
    root: str | Path, keep: int = 10, protect: set[str] | None = None
) -> int:
    """Keep only the newest `keep` snapshot directories; return how many were removed.

    Without bounded retention, every distinct dataset version writes a new CSV set
    and can fill the disk (a 400-run evaluation creates ~200 snapshots).
    """
    base = Path(root) / "snapshots"
    if not base.is_dir():
        return 0
    protected = set(protect or ())
    dirs = sorted(
        (p for p in base.iterdir() if p.is_dir() and p.name not in protected),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )
    removed = 0
    import shutil

    for stale in dirs[max(0, keep) :]:
        shutil.rmtree(stale, ignore_errors=True)
        removed += 1
    return removed


def load_snapshot(root: str | Path, sha: str) -> Dataset | None:
    """Load a snapshot only if its content hash matches the requested identity."""
    target = snapshot_dir(root, sha)
    if not target.is_dir() or not any(target.glob("*.csv")):
        return None
    dataset = Dataset.load_csvs(target)
    return dataset if dataset.sha256() == sha else None
