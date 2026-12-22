"""Error and fallback branches of the orchestrator, tested directly."""

from __future__ import annotations

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.protocol import ProtocolViolation
from crosscheck.store import RunStore


def _orchestrator(**settings) -> Orchestrator:
    return Orchestrator(Settings(**settings), EventStore(), RunStore())


class _BrokenWarehouse:
    def get(self, name: str):
        raise RuntimeError("warehouse unavailable")


def test_dataset_for_run_falls_back_when_the_warehouse_fails():
    orchestrator = Orchestrator(
        Settings(dataset_path="data/demo"),
        EventStore(),
        RunStore(),
        warehouse=_BrokenWarehouse(),
    )
    dataset = orchestrator._dataset_for_run({"dataset": "demo"})
    assert dataset.sha256() == demo_dataset().sha256()


def test_dataset_for_run_reads_a_file_source():
    orchestrator = _orchestrator(dataset_path="data/demo/orders.csv")
    assert orchestrator._dataset_for_run({"dataset": "x"}).sha256() == demo_dataset().sha256()


def test_the_projection_helpers_handle_an_empty_log():
    orchestrator = _orchestrator()
    assert orchestrator._plan_from([]) is None
    assert orchestrator._last_challenge([], 0) is None
    result = orchestrator._sql_result_from([])
    assert result.sql == "" and result.rows == []


def test_resume_without_a_recorded_proposal_is_a_protocol_violation():
    events, runs = EventStore(), RunStore()
    runs.create_run("run_1", "What was net revenue?", "demo", {})
    events.append("run_1", "run.status", "protocol", {"status": RunStatus.EXECUTING.value})
    with pytest.raises(ProtocolViolation, match="no recorded proposal"):
        Orchestrator(Settings(), events, runs).resume("run_1")
