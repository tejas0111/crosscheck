"""A metric is a declaration, not four edits across the package."""

from __future__ import annotations

from crosscheck import metrics
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.intent import parse_intent
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric


def _units_definition() -> metrics.MetricDefinition:
    def sql(filters: dict[str, str]) -> str:
        return "SELECT COUNT(*) AS units FROM order_items"

    def independent(
        dataset, segment=None, start=None, end=None, status=None, region=None
    ) -> dict:
        rows = dataset.table("order_items")
        return {
            "method": "recompute",
            "metric": "units",
            "value": float(len(rows)),
            "saw_status": status or "",
            "saw_region": region or "",
        }

    return metrics.MetricDefinition(
        name="units",
        label="Units sold",
        unit="items",
        tables=frozenset({"orders", "order_items", "refunds"}),
        first_pass_sql=sql,
        verified_sql=sql,
        independent=independent,
        keywords=("units", "items sold"),
    )


def test_a_user_can_declare_a_metric_without_editing_the_package():
    dataset = demo_dataset()
    metrics.register_metric(_units_definition())
    try:
        pack = metrics.pack_for(dataset.table_names)
        assert "units" in pack.metrics
        assert parse_intent("How many units did we sell?", pack.metrics).metric == "units"
        assert recompute_metric(dataset, metric="units")["value"] == len(
            dataset.table("order_items")
        )
        assert metrics.metric_label("units") == "Units sold"
        # every parsed filter reaches a declared metric's independent method
        assert recompute_metric(dataset, metric="units", status="completed")["saw_status"] == (
            "completed"
        )
        assert recompute_metric(dataset, metric="units", region="EMEA")["saw_region"] == "EMEA"

        events, runs = EventStore(), RunStore()
        outcome = Orchestrator(Settings(), events, runs).start(
            "How many units did we sell?", dataset, pace_ms=0
        )
        assert outcome.status is RunStatus.COMPLETED
        assert outcome.answer is not None
        # the declared SQL is used on the first pass: a retry would mean it was not
        assert outcome.answer.attempts == 1
    finally:
        metrics.unregister_metric("units")


def test_a_declared_metric_cannot_shadow_a_builtin():
    import pytest

    bad = _units_definition()
    bad = metrics.MetricDefinition(**{**bad.__dict__, "name": "revenue"})
    with pytest.raises(ValueError, match="already"):
        metrics.register_metric(bad)
