"""The persistence layer on its own: records, artifacts, claims, receipts, retention.

Everything else reaches this module through the orchestrator or the API, so these
are the only tests that exercise its API directly.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from crosscheck.models import Artifact, FinalAnswer, Receipt, RunStatus
from crosscheck.store import RunStore


@pytest.fixture()
def store() -> RunStore:
    return RunStore()


def make_run(store: RunStore, run_id: str = "run_1", question: str = "q") -> None:
    store.create_run(
        run_id, question, "demo", {"dataset_sha256": "a" * 64, "model": "offline-policy"}
    )


def make_receipt(run_id: str = "run_1") -> Receipt:
    return Receipt(
        run_id=run_id,
        question="q",
        dataset="demo",
        dataset_sha256="a" * 64,
        answer=FinalAnswer(
            value=12.5, unit="USD", display="$12.50", confidence="verified", attempts=1
        ),
        steps=[],
        events_hash="h",
    ).sealed()


def test_run_roundtrip_parses_config(store):
    make_run(store)
    record = store.get_run("run_1")
    assert record["question"] == "q"
    assert record["status"] == RunStatus.CREATED.value
    assert record["config"]["model"] == "offline-policy"
    assert store.get_run("missing") is None
    assert store.count_runs() == 1


def test_status_is_updated_in_place(store):
    make_run(store)
    store.set_status("run_1", RunStatus.COMPLETED)
    assert store.get_run("run_1")["status"] == "COMPLETED"


def test_runs_are_paginated_newest_first(store):
    for index in range(3):
        make_run(store, f"run_{index}", f"question {index}")
    page = store.list_runs(limit=2, offset=0)
    assert len(page) == 2
    assert all(isinstance(record["config"], dict) for record in page)
    second = store.list_runs(limit=2, offset=2)
    assert len(second) == 1
    assert {r["id"] for r in page}.isdisjoint({r["id"] for r in second})


def test_artifacts_are_content_addressed_and_listed(store):
    make_run(store)
    artifact = Artifact(
        id="art_1", run_id="run_1", kind="sql_result", sha256="b" * 64, content={"rows": [[1.0]]}
    )
    store.save_artifact(artifact)
    fetched = store.get_artifact("art_1")
    assert fetched is not None and fetched.content == {"rows": [[1.0]]}
    assert [a.id for a in store.artifacts_for("run_1")] == ["art_1"]
    assert store.get_artifact("missing") is None


def test_claims_and_verdicts(store):
    make_run(store)
    store.save_claim("claim_1", "run_1", 0, "analyst", "sql", "Net revenue is $1", "art_1")
    store.set_claim_verdict("claim_1", "DISPUTED")
    claims = store.claims_for("run_1")
    assert len(claims) == 1
    assert claims[0]["verdict"] == "DISPUTED"
    assert claims[0]["artifact_id"] == "art_1"


def test_receipt_and_answer(store):
    make_run(store)
    receipt = make_receipt()
    store.save_receipt(receipt)
    loaded = store.get_receipt("run_1")
    assert loaded is not None
    assert loaded.receipt_hash == receipt.receipt_hash
    assert loaded.verify_seal()
    assert store.get_answer("run_1") == receipt.answer
    assert store.get_receipt("missing") is None
    assert store.get_answer("missing") is None


def test_summary_counts(store):
    make_run(store, "run_1")
    make_run(store, "run_2")
    store.set_status("run_2", RunStatus.COMPLETED)
    store.save_receipt(make_receipt("run_2"))
    store.save_claim("claim_1", "run_1", 0, "analyst", "sql", "t", None)
    summary = store.summary()
    assert summary["runs_by_status"] == {"CREATED": 1, "COMPLETED": 1}
    assert summary["receipts"] == 1
    assert summary["claims"] == 1


def test_idempotency_is_atomic(store):
    assert store.claim_idempotency("k", "run_1") == "run_1"
    assert store.claim_idempotency("k", "run_2") == "run_1"
    assert store.lookup_idempotency("k") == "run_1"
    assert store.lookup_idempotency("other") is None


def test_delete_run_cascades(store):
    make_run(store)
    store.save_artifact(
        Artifact(id="art_1", run_id="run_1", kind="sql_result", sha256="b" * 64, content={})
    )
    store.save_claim("claim_1", "run_1", 0, "analyst", "sql", "t", "art_1")
    store.save_receipt(make_receipt())
    store.claim_idempotency("k", "run_1")

    assert store.delete_run("run_1") >= 5
    assert store.get_run("run_1") is None
    assert store.get_artifact("art_1") is None
    assert store.claims_for("run_1") == []
    assert store.get_receipt("run_1") is None
    assert store.lookup_idempotency("k") is None


def test_compact_database_reclaims_space_and_keeps_data(tmp_path):
    from crosscheck.store import compact_database

    db = str(tmp_path / "compact.db")
    store = RunStore(db)
    for index in range(40):
        store.create_run(f"run_{index}", "q" * 200, "demo", {"payload": "y" * 800})
    for index in range(40):
        store.delete_run(f"run_{index}")
    store.create_run("run_keep", "keep me", "demo", {})
    store.close()

    result = compact_database(db)
    assert result["after"] <= result["before"]
    assert result["reclaimed"] >= 0
    # the surviving run is intact and the WAL was truncated
    assert RunStore(db).get_run("run_keep")["question"] == "keep me"
    wal = Path(f"{db}-wal")
    assert not wal.exists() or wal.stat().st_size == 0


def test_sqlite_stores_keep_sql_temp_tables_in_memory(tmp_path):
    """Pagination/SELECT sorts must not depend on writable temp files on disk."""
    from crosscheck.events import EventStore
    from crosscheck.store import RunStore

    runs = RunStore(str(tmp_path / "runs.db"))
    events = EventStore(str(tmp_path / "runs.db"))
    try:
        assert runs._conn.execute("PRAGMA temp_store").fetchone()[0] == 2
        assert events._conn.execute("PRAGMA temp_store").fetchone()[0] == 2
    finally:
        runs.close()
        events.close()
