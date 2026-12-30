"""Append-only, hash-chained event store.

The event log is the source of truth: run state, claims and receipts are projections
that can be rebuilt from it. Each event hashes the previous hash, so any edit to
history is detectable, and `verify_chain` re-checks the whole run.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .config import scope_db_path, validate_workspace
from .models import Event, canonical_json, sha256_text, utcnow

GENESIS = "0" * 64

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    run_id    TEXT NOT NULL,
    seq       INTEGER NOT NULL,
    type      TEXT NOT NULL,
    actor     TEXT NOT NULL,
    payload   TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    hash      TEXT NOT NULL,
    ts        TEXT NOT NULL,
    PRIMARY KEY (run_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_events_run_seq ON events(run_id, seq);
"""


def event_hash(
    run_id: str, seq: int, type_: str, actor: str, payload: dict[str, Any], prev_hash: str, ts: str
) -> str:
    body = {
        "run_id": run_id,
        "seq": seq,
        "type": type_,
        "actor": actor,
        "payload": payload,
        "prev_hash": prev_hash,
        "ts": ts,
    }
    return sha256_text(canonical_json(body))


def connect_store(path: str) -> sqlite3.Connection:
    uri = str(path).startswith("file:")
    if not uri and path not in (":memory:", ""):
        db = Path(path)
        if db.is_dir():
            raise ValueError(
                f"{path!r} is a directory; CROSSCHECK_DB/--db must be a SQLite database "
                "file path (e.g. crosscheck.db)"
            )
        db.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(path, check_same_thread=False, uri=uri)


def _transient_append_error(exc: sqlite3.Error) -> bool:
    """Whether an append exception is a retryable collision or SQLite lock."""
    if isinstance(exc, sqlite3.IntegrityError):
        message = str(exc).lower()
        return (
            "unique constraint failed" in message
            and "events.run_id" in message
            and "events.seq" in message
        )
    if isinstance(exc, sqlite3.OperationalError):
        code = getattr(exc, "sqlite_errorcode", None)
        if isinstance(code, int) and (code & 0xFF) in {5, 6}:  # SQLITE_BUSY / SQLITE_LOCKED
            return True
        message = str(exc).lower()
        return "locked" in message or "busy" in message
    return False


class EventStore:
    def __init__(self, path: str = ":memory:", workspace: str = "") -> None:
        self._workspace = validate_workspace(workspace)
        self.path = scope_db_path(path, self._workspace)
        self._conn = connect_store(self.path)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        # In-process wakeups for SSE: an append bumps the run's version and notifies.
        self._condition = threading.Condition()
        self._versions: dict[str, int] = {}
        # Several processes starting on a fresh database at once can race the WAL
        # switch / schema creation before busy_timeout applies; retry that transient
        # lock instead of failing a worker during construction.
        deadline = time.monotonic() + 30.0
        for attempt in range(300):
            try:
                with self._lock, self._conn:
                    self._conn.execute("PRAGMA busy_timeout=15000")
                    self._conn.execute("PRAGMA temp_store=MEMORY")
                    self._conn.execute("PRAGMA journal_mode=WAL")
                    self._conn.executescript(_SCHEMA)
                break
            except sqlite3.OperationalError as exc:
                if (
                    attempt == 299
                    or time.monotonic() >= deadline
                    or not _transient_append_error(exc)
                ):
                    raise
                import random

                time.sleep(min(0.005 * (attempt + 1), 0.05) + random.uniform(0, 0.01))

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # -- write -----------------------------------------------------------------
    def append(
        self, run_id: str, type_: str, actor: str, payload: dict[str, Any] | None = None
    ) -> Event:
        payload = payload or {}
        # The process-local lock does not stop a second process from allocating the
        # same seq; the primary key does, and the loser retries with a fresh read.
        seq, prev_hash, ts, digest = 0, GENESIS, "", ""
        # Retry only known transient errors (seq collision / SQLite BUSY-LOCKED),
        # bounded by both attempts and wall-clock time so permanent DB errors fail fast.
        deadline = time.monotonic() + 30.0
        for attempt in range(300):
            try:
                with self._lock, self._conn:
                    row = self._conn.execute(
                        "SELECT seq, hash FROM events WHERE run_id = ? "
                        "ORDER BY seq DESC LIMIT 1",
                        (run_id,),
                    ).fetchone()
                    seq = int(row["seq"]) + 1 if row else 1
                    prev_hash = str(row["hash"]) if row else GENESIS
                    ts = utcnow()
                    digest = event_hash(run_id, seq, type_, actor, payload, prev_hash, ts)
                    self._conn.execute(
                        "INSERT INTO events "
                        "(run_id, seq, type, actor, payload, prev_hash, hash, ts) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            run_id,
                            seq,
                            type_,
                            actor,
                            canonical_json(payload),
                            prev_hash,
                            digest,
                            ts,
                        ),
                    )
                break
            except (sqlite3.IntegrityError, sqlite3.OperationalError) as exc:
                # Cross-process seq collisions raise IntegrityError; a busy WAL
                # can raise OperationalError even with busy_timeout set. Retry
                # only those transient forms; disk-full/read-only/schema errors fail fast.
                if attempt == 299 or time.monotonic() >= deadline:
                    raise
                if not _transient_append_error(exc):
                    raise
                import random

                time.sleep(min(0.002 * (attempt + 1), 0.05) + random.uniform(0, 0.01))
        with self._condition:
            self._versions[run_id] = self._versions.get(run_id, 0) + 1
            self._condition.notify_all()
        return Event(
            run_id=run_id,
            seq=seq,
            type=type_,
            actor=actor,
            payload=payload,
            prev_hash=prev_hash,
            hash=digest,
            ts=ts,
        )

    # -- read ------------------------------------------------------------------
    def read(self, run_id: str, after: int = 0) -> list[Event]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM events WHERE run_id = ? AND seq > ? ORDER BY seq",
                (run_id, after),
            ).fetchall()
        return [
            Event(
                run_id=r["run_id"],
                seq=r["seq"],
                type=r["type"],
                actor=r["actor"],
                payload=_loads(r["payload"]),
                prev_hash=r["prev_hash"],
                hash=r["hash"],
                ts=r["ts"],
            )
            for r in rows
        ]

    def tail(self, run_id: str, after: int = 0, done: Any = None) -> Iterator[Event]:
        """Yield events as they appear. `done` is a callable checked after each poll."""
        seq = after
        import time

        while True:
            batch = self.read(run_id, seq)
            for event in batch:
                seq = event.seq
                yield event
            if done is not None and done():
                # one last drain to avoid losing a race with the final event
                for event in self.read(run_id, seq):
                    seq = event.seq
                    yield event
                return
            time.sleep(0.05)

    def version(self, run_id: str) -> int:
        with self._condition:
            return self._versions.get(run_id, 0)

    def wait_for_change(self, run_id: str, seen: int, timeout: float = 1.0) -> int:
        """Block until the run has new events (or the timeout); returns the version.

        The timeout is the fallback for appends from another process, which cannot
        notify this one.
        """
        with self._condition:
            self._condition.wait_for(
                lambda: self._versions.get(run_id, 0) != seen, timeout=timeout
            )
            return self._versions.get(run_id, 0)

    def verify_chain(self, run_id: str) -> bool:
        prev = GENESIS
        for event in self.read(run_id):
            expected = event_hash(
                event.run_id,
                event.seq,
                event.type,
                event.actor,
                event.payload,
                prev,
                event.ts,
            )
            if event.prev_hash != prev or event.hash != expected:
                return False
            prev = event.hash
        return True

    def delete_run(self, run_id: str) -> int:
        """Remove a run's events. Returns the number deleted."""
        with self._lock, self._conn:
            cursor = self._conn.execute("DELETE FROM events WHERE run_id = ?", (run_id,))
        return int(cursor.rowcount)

    def counts_by_type(self) -> dict[str, int]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT type, COUNT(*) AS c FROM events GROUP BY type ORDER BY type"
            ).fetchall()
        return {r["type"]: int(r["c"]) for r in rows}

    def events_hash(self, run_id: str) -> str:
        """A single digest for the whole run, used in receipts."""
        return sha256_text("".join(e.hash for e in self.read(run_id)))


def _loads(raw: str) -> dict[str, Any]:
    import json

    value: dict[str, Any] = json.loads(raw)
    return value
