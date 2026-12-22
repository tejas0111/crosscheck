"""The event log must be tamper-evident and replayable."""

from __future__ import annotations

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


def test_read_after_seq():
    store = EventStore()
    for i in range(3):
        store.append("run_1", "step", "system", {"i": i})
    assert [e.seq for e in store.read("run_1", after=1)] == [2, 3]
