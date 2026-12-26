"""The event log must be tamper-evident and replayable."""

from __future__ import annotations

import pytest

from crosscheck.events import GENESIS, EventStore


def test_append_and_read():
    store = EventStore()
    first = store.append("run_1", "run.created", "system", {"question": "q"})
    second = store.append("run_1", "run.status", "protocol", {"status": "PLANNING"})
    assert first.seq == 1 and second.seq == 2
    assert first.prev_hash == GENESIS
    assert second.prev_hash == first.hash
    events = store.read("run_1")
    assert [e.seq for e in events] == [1, 2]
    assert events[0].payload == {"question": "q"}


def test_runs_are_isolated():
    store = EventStore()
    store.append("run_1", "a", "system", {})
    store.append("run_2", "b", "system", {})
    assert [e.type for e in store.read("run_1")] == ["a"]
    assert [e.type for e in store.read("run_2")] == ["b"]


def test_verify_chain_passes_for_untouched_log():
    store = EventStore()
    for i in range(5):
        store.append("run_1", "step", "system", {"i": i})
    assert store.verify_chain("run_1") is True


def test_verify_chain_detects_tampering():
    store = EventStore()
    for i in range(5):
        store.append("run_1", "step", "system", {"i": i})
    with store._conn:  # noqa: SLF001 - deliberate tamper in a test
        store._conn.execute(
            "UPDATE events SET payload = ? WHERE run_id = ? AND seq = ?",
            ('{"i": 999}', "run_1", 3),
        )
    assert store.verify_chain("run_1") is False


def test_events_hash_changes_with_content():
    store = EventStore()
    store.append("run_1", "a", "system", {"x": 1})
    first = store.events_hash("run_1")
    store.append("run_1", "b", "system", {"x": 2})
    assert store.events_hash("run_1") != first


def _append_worker(db: str, count: int) -> None:
    store = EventStore(db)
    for i in range(count):
        store.append("run_shared", "step", "system", {"worker": count, "i": i})
    store.close()


def test_concurrent_process_appends_keep_a_valid_hash_chain(tmp_path):
    """Two processes racing on seq must retry with a fresh read, not corrupt the chain."""
    import multiprocessing

    # Spawn, not fork: the test process runs background threads, and forking a
    # multi-threaded process inside a full pytest run can deadlock the children.
    ctx = multiprocessing.get_context("spawn")
    db = str(tmp_path / "shared.db")
    procs = [ctx.Process(target=_append_worker, args=(db, 20)) for _ in range(5)]
    for proc in procs:
        proc.start()
    for proc in procs:
        proc.join(timeout=60)
        assert proc.exitcode == 0

    store = EventStore(db)
    events = store.read("run_shared")
    assert len(events) == 100
    assert [e.seq for e in events] == list(range(1, 101))
    assert store.verify_chain("run_shared") is True
    store.close()


def test_counts_by_type():
    store = EventStore()
    store.append("run_1", "a", "system", {})
    store.append("run_1", "a", "system", {})
    store.append("run_1", "b", "system", {})
    assert store.counts_by_type() == {"a": 2, "b": 1}


def test_tail_streams_then_stops_when_done():
    store = EventStore()
    store.append("run_1", "a", "system", {})
    finished = {"value": False}
    stream = store.tail("run_1", done=lambda: finished["value"])
    assert next(stream).type == "a"
    finished["value"] = True
    with pytest.raises(StopIteration):
        next(stream)


def test_read_after_seq():
    store = EventStore()
    for i in range(3):
        store.append("run_1", "step", "system", {"i": i})
    assert [e.seq for e in store.read("run_1", after=1)] == [2, 3]


def test_the_chain_check_is_available_from_the_cli(tmp_path, capsys):
    """The event log's integrity check must be reachable, not just importable."""
    from crosscheck.cli import main
    from crosscheck.store import RunStore

    db = str(tmp_path / "cli.db")
    store = EventStore(db)
    RunStore(db).create_run("run_1", "a question", "demo", {})
    store.append("run_1", "step", "system", {"i": 0})

    assert main(["verify-chain", "--db", db]) == 0
    assert "CHAIN OK run_1" in capsys.readouterr().out

    with store._conn:  # noqa: SLF001 - deliberate tamper in a test
        store._conn.execute(
            "UPDATE events SET payload = ? WHERE run_id = ? AND seq = ?",
            ('{"i": 9}', "run_1", 1),
        )
    assert main(["verify-chain", "--db", db]) == 1
    assert "CHAIN BROKEN run_1" in capsys.readouterr().out


def test_waiting_for_new_events_wakes_on_append():
    """SSE should be woken by an append, not poll for it."""
    import threading
    import time

    store = EventStore()
    seen = store.version("run_1")
    writer = threading.Thread(
        target=lambda: (time.sleep(0.05), store.append("run_1", "step", "system", {}))
    )
    writer.start()
    started = time.perf_counter()
    version = store.wait_for_change("run_1", seen, timeout=5.0)
    elapsed = time.perf_counter() - started
    writer.join()
    assert version != seen
    assert elapsed < 4.0


def test_waiting_for_new_events_times_out():
    import time

    store = EventStore()
    started = time.perf_counter()
    assert store.wait_for_change("run_1", store.version("run_1"), timeout=0.1) == 0
    assert time.perf_counter() - started >= 0.09


def test_an_append_retries_after_a_sequence_collision(tmp_path, monkeypatch):
    """Two processes can allocate the same seq; the loser must retry, not crash."""
    import sqlite3

    class FlakyConnection:
        """Delegates to the real connection but fails the first INSERT once."""

        def __init__(self, conn) -> None:
            self._conn = conn
            self.collided = False

        def execute(self, sql, *args):
            if sql.strip().startswith("INSERT INTO events") and not self.collided:
                self.collided = True
                raise sqlite3.IntegrityError(
                    "UNIQUE constraint failed: events.run_id, events.seq"
                )
            return self._conn.execute(sql, *args)

        def __enter__(self):
            return self._conn.__enter__()

        def __exit__(self, *exc):
            return self._conn.__exit__(*exc)

        def __getattr__(self, name):
            return getattr(self._conn, name)

    store = EventStore(str(tmp_path / "shared.db"))
    monkeypatch.setattr(store, "_conn", FlakyConnection(store._conn))
    event = store.append("run_1", "step", "system", {"i": 0})
    assert event.seq == 1
    assert [e.seq for e in store.read("run_1")] == [1]


def test_permanent_operational_error_is_not_retried(tmp_path, monkeypatch):
    import sqlite3
    import time

    class BrokenConnection:
        def __init__(self, conn) -> None:
            self._conn = conn

        def execute(self, sql, *args):
            if sql.strip().startswith("INSERT INTO events"):
                raise sqlite3.OperationalError("attempt to write a readonly database")
            return self._conn.execute(sql, *args)

        def __enter__(self):
            return self._conn.__enter__()

        def __exit__(self, *exc):
            return self._conn.__exit__(*exc)

        def __getattr__(self, name):
            return getattr(self._conn, name)

    store = EventStore(str(tmp_path / "permanent.db"))
    monkeypatch.setattr(store, "_conn", BrokenConnection(store._conn))
    started = time.monotonic()
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        store.append("run_1", "step", "system", {})
    assert time.monotonic() - started < 2.0
    store.close()


def test_transient_locked_error_is_retried(tmp_path, monkeypatch):
    import sqlite3

    class LockedOnce:
        def __init__(self, conn) -> None:
            self._conn = conn
            self.locked = False

        def execute(self, sql, *args):
            if sql.strip().startswith("INSERT INTO events") and not self.locked:
                self.locked = True
                raise sqlite3.OperationalError("database is locked")
            return self._conn.execute(sql, *args)

        def __enter__(self):
            return self._conn.__enter__()

        def __exit__(self, *exc):
            return self._conn.__exit__(*exc)

        def __getattr__(self, name):
            return getattr(self._conn, name)

    store = EventStore(str(tmp_path / "locked.db"))
    monkeypatch.setattr(store, "_conn", LockedOnce(store._conn))
    event = store.append("run_1", "step", "system", {"ok": True})
    assert event.seq == 1
    store.close()
