"""Projections of the event log: runs, artifacts, claims and receipts.

The event log is the source of truth; these tables exist so the UI and the receipt
verifier can read state without replaying every event.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from typing import Any

from .config import scope_db_path, validate_workspace
from .events import connect_store
from .models import Artifact, Event, FinalAnswer, Receipt, RunStatus, utcnow

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id         TEXT PRIMARY KEY,
    question   TEXT NOT NULL,
    dataset    TEXT NOT NULL,
    status     TEXT NOT NULL,
    config     TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS artifacts (
    id         TEXT PRIMARY KEY,
    run_id     TEXT NOT NULL,
    kind       TEXT NOT NULL,
    sha256     TEXT NOT NULL,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id          TEXT PRIMARY KEY,
    run_id      TEXT NOT NULL,
    attempt     INTEGER NOT NULL,
    role        TEXT NOT NULL,
    method      TEXT NOT NULL,
    text        TEXT NOT NULL,
    artifact_id TEXT,
    verdict     TEXT,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS idempotency (
    key        TEXT PRIMARY KEY,
    run_id     TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS receipts (
    run_id       TEXT PRIMARY KEY,
    body         TEXT NOT NULL,
    receipt_hash TEXT NOT NULL,
    created_at   TEXT NOT NULL
);
"""


class RunStore:
    """Persistent store for run state, artifacts, claims and receipts.

    The database file path is namespaced by *workspace* when set (appended
    with ``_<workspace>``) so multiple workspaces can coexist in the same
    directory without interfering with each other.  When *workspace* is empty
    the default single-tenant behaviour is preserved exactly.  ``:memory:``
    workspaces use an isolated shared-cache in-memory URI rather than a file.
    """

    def __init__(self, path: str = ":memory:", workspace: str = "") -> None:
        self._workspace = validate_workspace(workspace)
        self.path = scope_db_path(path, self._workspace)
        self._conn = connect_store(self.path)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock, self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA temp_store=MEMORY")
            self._conn.execute("PRAGMA busy_timeout=15000")
            self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # -- runs ------------------------------------------------------------------
    def create_run(self, run_id: str, question: str, dataset: str, config: dict[str, Any]) -> None:
        now = utcnow()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO runs (id, question, dataset, status, config, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (run_id, question, dataset, RunStatus.CREATED.value, json.dumps(config), now, now),
            )

    def count_runs(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])

    def set_status(self, run_id: str, status: RunStatus) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE runs SET status = ?, updated_at = ? WHERE id = ?",
                (status.value, utcnow(), run_id),
            )

    def update_run_dataset(self, run_id: str, dataset: str, config: dict[str, Any]) -> None:
        """Update the dataset and config of an existing run (e.g. after auto-fallback)."""
        now = utcnow()
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE runs SET dataset = ?, config = ?, updated_at = ? WHERE id = ?",
                (dataset, json.dumps(config), now, run_id),
            )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        out = dict(row)
        out["config"] = json.loads(out["config"])
        return out

    def list_runs(self, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT r.*, p.body AS receipt_body FROM runs r "
                "LEFT JOIN receipts p ON p.run_id = r.id "
                "ORDER BY r.created_at DESC, r.id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        out = []
        for row in rows:
            record = dict(row)
            body = record.pop("receipt_body", None)
            record["config"] = json.loads(record["config"])
            record["answer"] = json.loads(body)["answer"] if body else None
            out.append(record)
        return out

    def parts_for(self, run_id: str) -> list[dict[str, Any]]:
        """Return the {run_id}-pN runs created for a multi-part question."""
        safe = run_id.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        with self._lock:
            rows = self._conn.execute(
                "SELECT r.*, p.body AS receipt_body FROM runs r "
                "LEFT JOIN receipts p ON p.run_id = r.id "
                "WHERE r.id LIKE ? ESCAPE '\\' ORDER BY r.id",
                (f"{safe}-p%",),
            ).fetchall()
        out = []
        for row in rows:
            record = dict(row)
            body = record.pop("receipt_body", None)
            record["config"] = json.loads(record["config"])
            record["answer"] = json.loads(body)["answer"] if body else None
            out.append(record)
        return out

    # -- artifacts -------------------------------------------------------------
    def save_artifact(self, artifact: Artifact) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO artifacts (id, run_id, kind, sha256, content, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    artifact.id,
                    artifact.run_id,
                    artifact.kind,
                    artifact.sha256,
                    json.dumps(artifact.content, default=str),
                    artifact.created_at,
                ),
            )

    def get_artifact(self, artifact_id: str) -> Artifact | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM artifacts WHERE id = ?", (artifact_id,)
            ).fetchone()
        if row is None:
            return None
        return Artifact(
            id=row["id"],
            run_id=row["run_id"],
            kind=row["kind"],
            sha256=row["sha256"],
            content=json.loads(row["content"]),
            created_at=row["created_at"],
        )

    def artifacts_for(self, run_id: str) -> list[Artifact]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM artifacts WHERE run_id = ? ORDER BY created_at", (run_id,)
            ).fetchall()
        return [
            Artifact(
                id=r["id"],
                run_id=r["run_id"],
                kind=r["kind"],
                sha256=r["sha256"],
                content=json.loads(r["content"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    # -- claims ----------------------------------------------------------------
    def save_claim(
        self,
        claim_id: str,
        run_id: str,
        attempt: int,
        role: str,
        method: str,
        text: str,
        artifact_id: str | None,
        verdict: str | None = None,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO claims "
                "(id, run_id, attempt, role, method, text, artifact_id, verdict, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (claim_id, run_id, attempt, role, method, text, artifact_id, verdict, utcnow()),
            )

    def set_claim_verdict(self, claim_id: str, verdict: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("UPDATE claims SET verdict = ? WHERE id = ?", (verdict, claim_id))

    def claims_for(self, run_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM claims WHERE run_id = ? ORDER BY created_at", (run_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    # -- receipts --------------------------------------------------------------
    def save_receipt(self, receipt: Receipt) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO receipts (run_id, body, receipt_hash, created_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    receipt.run_id,
                    receipt.model_dump_json(),
                    receipt.receipt_hash,
                    utcnow(),
                ),
            )

    def get_receipt(self, run_id: str) -> Receipt | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT body FROM receipts WHERE run_id = ?", (run_id,)
            ).fetchone()
        return Receipt.model_validate_json(row["body"]) if row else None

    def referenced_dataset_hashes(self) -> set[str]:
        """Dataset identities needed to re-verify every sealed receipt."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT DISTINCT json_extract(body, '$.dataset_sha256') AS sha "
                "FROM receipts"
            ).fetchall()
        return {str(row["sha"]) for row in rows if row["sha"]}

    def delete_run(self, run_id: str) -> int:
        """Delete a run and everything projected from it. Returns rows removed."""
        removed = 0
        with self._lock, self._conn:
            for table in ("artifacts", "claims", "receipts", "idempotency", "runs"):
                column = "run_id" if table != "runs" else "id"
                cursor = self._conn.execute(
                    f"DELETE FROM {table} WHERE {column} = ?", (run_id,)
                )
                removed += int(cursor.rowcount)
        return removed

    # -- idempotency -----------------------------------------------------------
    def claim_idempotency(self, key: str, run_id: str) -> str:
        """Store key -> run_id, or return the run already stored for the key.

        INSERT OR IGNORE plus the primary key makes this atomic: two concurrent
        requests with the same key can never start two runs.
        """
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "INSERT OR IGNORE INTO idempotency (key, run_id, created_at) VALUES (?, ?, ?)",
                (key, run_id, utcnow()),
            )
            if cursor.rowcount == 1:
                return run_id
            row = self._conn.execute(
                "SELECT run_id FROM idempotency WHERE key = ?", (key,)
            ).fetchone()
        return str(row["run_id"])

    def lookup_idempotency(self, key: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT run_id FROM idempotency WHERE key = ?", (key,)
            ).fetchone()
        return str(row["run_id"]) if row else None

    def summary(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT status, COUNT(*) AS c FROM runs GROUP BY status"
            ).fetchall()
            receipts = int(
                self._conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]
            )
            claims = int(self._conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0])
        return {
            "runs_by_status": {r["status"]: int(r["c"]) for r in rows},
            "receipts": receipts,
            "claims": claims,
        }

    def get_answer(self, run_id: str) -> FinalAnswer | None:
        receipt = self.get_receipt(run_id)
        return receipt.answer if receipt else None


def compact_database(path: str) -> dict[str, int]:
    """Checkpoint the WAL and rebuild the database file. Returns sizes in bytes.

    Long-lived SQLite databases accumulate a write-ahead log and free pages after
    deletions (a pruned run store can hold far more than its live rows). Stop the
    server first: VACUUM needs an exclusive moment.
    """
    import os

    is_file_path = path not in (":memory:", "") and not path.startswith("file:")

    def size() -> int:
        if not is_file_path:
            return 0
        return sum(
            os.path.getsize(name)
            for name in (path, f"{path}-wal", f"{path}-shm")
            if os.path.exists(name)
        )

    before = size()
    conn = connect_store(path)
    try:
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.execute("VACUUM")
    finally:
        conn.close()
    after = size()
    return {"before": before, "after": after, "reclaimed": max(0, before - after)}


def substantive_events(events: list[Event]) -> list[Event]:
    """Events that make up the evidential record (bookkeeping excluded)."""
    kinds = {
        "plan.created",
        "claim.proposed",
        "artifact.created",
        "challenge.issued",
        "verdict.rendered",
        "adjudication.ruled",
        "retry.requested",
        "run.completed",
    }
    return [e for e in events if e.type in kinds]
