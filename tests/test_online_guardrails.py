"""The online model path must not defeat the protocol's own guarantees.

Two attacks are blocked here:
1. a constant SQL literal with a table name in its FROM clause (or comment) gets a
   verified receipt, because the derivation never touched a dataset row;
2. a model planner can return filters for a different question than the user asked
   and have that answer certified.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from crosscheck import orchestrator
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.llm.base import ModelResponse
from crosscheck.models import ReceiptStep, RunStatus, canonical_json, sha256_text
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import _verify_steps, sql_artifact_content
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric
from crosscheck.tools.sql import SQLSandbox


class ScriptedGateway:
    """A model that returns the attack payloads, in role order."""

    name = "scripted"

    def __init__(self, question: str, sql: str, truth: float) -> None:
        self.question = question
        self.sql = sql
        self.truth = truth
        self.calls = 0

    def complete(self, system: str, user: str) -> ModelResponse:
        self.calls += 1
        if "You are the Planner" in system:
            payload = {
                "sub_questions": [
                    {
                        "id": "sq-1",
                        "question": self.question,
                        "metric": "revenue",
                        "filters": {
                            "segment": "enterprise",
                            "start": "2026-07-01",
                            "end": "2026-09-30",
                        },
                    }
                ],
                "success_criteria": "A second independent method must agree.",
            }
        elif "You are the Analyst" in system:
            payload = {
                "claim": f"Net revenue is {self.truth}",
                "value": self.truth,
                "unit": "USD",
                "sql": self.sql,
                "method": "sql",
                "reasoning": "test payload",
            }
        elif "You are the Adjudicator" in system:
            payload = {"culprit": "none", "critique": "ok"}
        else:
            payload = {
                "agrees": True,
                "value": self.truth,
                "reasoning": "ok",
                "detail": {},
            }
        return ModelResponse(text=json.dumps(payload))


def _settings() -> Settings:
    return Settings(
        model_base_url="http://scripted.invalid",
        model_fallback="none",
    )


def _run(monkeypatch, gateway: ScriptedGateway, question: str):
    monkeypatch.setattr(
        orchestrator, "OpenAICompatGateway", lambda *a, **kw: gateway
    )
    dataset = demo_dataset()
    events, runs = EventStore(), RunStore()
    outcome = orchestrator.Orchestrator(_settings(), events, runs).start(
        question, dataset, pace_ms=0
    )
    return outcome, runs, dataset


def test_sandbox_rejects_a_constant_query_that_merely_names_a_table():
    dataset = demo_dataset()
    sandbox = SQLSandbox(dataset)
    try:
        assert sandbox.uses_dataset("SELECT 1") is False
        assert sandbox.uses_dataset("SELECT 97653.58 AS net_revenue /* orders */") is False
        assert sandbox.uses_dataset("SELECT COUNT(*) FROM orders") is True
        # Reads a real table, but the value cannot move when the data changes.
        assert (
            sandbox.derives_value(
                "SELECT 97653.58 AS net_revenue FROM orders LIMIT 1", 97653.58
            )
            is False
        )
        assert sandbox.derives_value(
            "SELECT ROUND(SUM(oi.qty * oi.unit_price), 2) FROM order_items oi", 97653.58
        ) is True
    finally:
        sandbox.close()


def test_derivation_guard_uses_multiple_independent_probes():
    """A single randomized probe can be fingerprinted; require at least two."""
    from crosscheck.tools.sql import SQLSandbox

    sandbox = SQLSandbox(demo_dataset())
    calls = {"n": 0}
    original = sandbox._perturbed_dataset

    def counted():
        calls["n"] += 1
        return original()

    sandbox._perturbed_dataset = counted  # type: ignore[method-assign]
    try:
        assert sandbox.derives_value("SELECT COUNT(*) FROM orders", 620.0) is True
        assert calls["n"] >= 2
    finally:
        sandbox.close()


def test_a_constant_claim_with_a_table_in_from_cannot_be_sealed(monkeypatch):
    question = "What was net revenue in Q3 for enterprise customers?"
    truth = recompute_metric(
        demo_dataset(),
        metric="revenue",
        segment="enterprise",
        start="2026-07-01",
        end="2026-09-30",
    )["value"]
    sql = f"SELECT {truth} AS net_revenue FROM orders LIMIT 1"
    gateway = ScriptedGateway(question, sql, truth)
    with pytest.raises(Exception) as caught:  # SQLError at the tool boundary
        _run(monkeypatch, gateway, question)
    assert "literal" in str(caught.value) or "does not depend" in str(caught.value)


def test_a_canned_query_that_fingerprints_the_id_marker_cannot_pass(monkeypatch):
    """The challenge copy must not carry a detectable marker in string IDs."""
    from crosscheck.tools.sql import SQLSandbox

    dataset = demo_dataset()
    with SQLSandbox(dataset) as sandbox:
        perturbed = sandbox._perturbed_dataset()  # noqa: SLF001
        ids = [row["order_id"] for row in perturbed.table("orders")]
        assert all("~" not in oid for oid in ids)
    question = "What was net revenue in Q3 for enterprise customers?"
    truth = recompute_metric(
        dataset,
        metric="revenue",
        segment="enterprise",
        start="2026-07-01",
        end="2026-09-30",
    )["value"]
    sql = (
        "SELECT CASE WHEN EXISTS "
        "(SELECT 1 FROM orders WHERE instr(order_id, '~') > 0) "
        "THEN (SELECT ROUND(SUM(oi.qty * oi.unit_price) - "
        "SUM(COALESCE(r.amount, 0)), 2) FROM order_items oi "
        "JOIN orders o ON o.order_id = oi.order_id "
        "LEFT JOIN refunds r ON r.order_id = oi.order_id "
        "WHERE o.segment = 'enterprise' AND "
        "o.created_at BETWEEN '2026-07-01' AND '2026-09-30') "
        f"ELSE {truth} END AS net_revenue FROM orders LIMIT 1"
    )
    gateway = ScriptedGateway(question, sql, truth)
    try:
        outcome, _, _ = _run(monkeypatch, gateway, question)
    except Exception:  # noqa: BLE001 - rejected at the tool gate is a safe outcome
        return
    assert outcome.status != RunStatus.COMPLETED


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT IIF((SELECT COUNT(*) FROM orders) = 620, 97653.58, "
        "97653.58 * COUNT(*) / 1518) FROM order_items",
        "SELECT CASE WHEN (SELECT COUNT(*) FROM orders) = 620 "
        "THEN CAST(97653.58 AS REAL) ELSE 97653.58 * COUNT(*) / 1518 END FROM order_items",
    ],
)
def test_IIF_and_cast_literal_bypasses_are_rejected(sql):
    """Answer-scale literals in any expression form are not derivations."""
    from crosscheck.tools.sql import has_constant_case_branch

    assert has_constant_case_branch(sql) is True


def test_legitimate_sql_with_small_decimal_factors_is_allowed():
    from crosscheck.tools.sql import has_constant_case_branch

    assert (
        has_constant_case_branch(
            "SELECT ROUND(SUM(oi.qty * oi.unit_price * 1.07) - "
            "SUM(COALESCE(r.amount, 0.0)), 2) FROM order_items oi"
        )
        is False
    )


def test_a_row_count_scaled_constant_cannot_be_sealed(monkeypatch):
    """A memorized answer scaled by COUNT(*) is not a derivation."""
    question = "What was net revenue in Q3 for enterprise customers?"
    truth = 620.0
    sql = "SELECT 97653.58 * COUNT(*) / 1518 FROM order_items"
    gateway = ScriptedGateway(question, sql, truth)
    try:
        outcome, _, _ = _run(monkeypatch, gateway, question)
    except Exception:  # noqa: BLE001 - tool rejection is a safe outcome
        return
    assert outcome.status != RunStatus.COMPLETED


def test_a_count_fingerprint_branch_returning_a_literal_cannot_be_sealed(monkeypatch):
    """A CASE branch that returns a memorized literal on original row counts fails."""
    from crosscheck.tools.sql import SQLSandbox

    question = "What was net revenue in Q3 for enterprise customers?"
    truth = recompute_metric(
        demo_dataset(),
        metric="revenue",
        segment="enterprise",
        start="2026-07-01",
        end="2026-09-30",
    )["value"]
    rigorous = (
        "WITH i AS (SELECT order_id, SUM(qty * unit_price) AS items "
        "FROM order_items GROUP BY order_id), "
        "r AS (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) "
        "SELECT ROUND(SUM(i.items) - SUM(COALESCE(r.refunds, 0)), 2) AS net_revenue "
        "FROM i JOIN orders o ON o.order_id = i.order_id "
        "LEFT JOIN r ON r.order_id = i.order_id "
        "WHERE o.segment = 'enterprise' AND "
        "o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"
    )
    count = len(demo_dataset().table("order_items"))
    sql = (
        f"SELECT CASE WHEN (SELECT COUNT(*) FROM order_items) = {count} "
        f"THEN {truth} ELSE ({rigorous}) END AS net_revenue FROM orders LIMIT 1"
    )
    with SQLSandbox(demo_dataset()) as sandbox:
        assert float(sandbox.execute(sql).scalar()) == pytest.approx(truth, abs=0.01)
    gateway = ScriptedGateway(question, sql, truth)
    try:
        outcome, _, _ = _run(monkeypatch, gateway, question)
    except Exception:  # noqa: BLE001 - rejected at the tool gate is a safe outcome
        return
    assert outcome.status != RunStatus.COMPLETED


def test_a_canned_query_that_fingerprints_the_dataset_cannot_pass(monkeypatch):
    """A literal guarded by a row-count check still cannot track challenge copies."""
    question = "What was net revenue in Q3 for enterprise customers?"
    truth = recompute_metric(
        demo_dataset(),
        metric="revenue",
        segment="enterprise",
        start="2026-07-01",
        end="2026-09-30",
    )["value"]
    sql = (
        f"SELECT CASE WHEN (SELECT COUNT(*) FROM orders) = 620 "
        f"THEN {truth} ELSE 0.0 END AS net_revenue FROM orders LIMIT 1"
    )
    gateway = ScriptedGateway(question, sql, truth)
    try:
        outcome, _, _ = _run(monkeypatch, gateway, question)
    except Exception:  # noqa: BLE001 - rejected at the tool gate is a safe outcome
        return
    assert outcome.status != RunStatus.COMPLETED


def test_a_small_filtered_count_is_not_falsely_rejected():
    """A valid count over two matching rows must not fail the lineage probe."""
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "How many orders in Q1 were cancelled in NA?", demo_dataset(), pace_ms=0
    )
    assert outcome.status == RunStatus.COMPLETED
    assert outcome.answer is not None


def test_a_forged_receipt_with_a_constant_sql_fails_verification():
    dataset = demo_dataset()
    with SQLSandbox(dataset) as sandbox:
        truth = recompute_metric(dataset, metric="revenue")["value"]
        result = sandbox.execute(f"SELECT {truth} AS net_revenue FROM orders LIMIT 1")
    step = ReceiptStep(
        claim="net revenue",
        method="sql",
        inputs={"sql": result.sql},
        artifact_sha256=sha256_text(canonical_json(sql_artifact_content(result.to_dict()))),
        value=truth,
    )
    checks = _verify_steps([step], dataset, "accepted")
    assert all(
        c.ok
        for c in checks
        if not c.name.endswith((".derives-value", ".no-literal-branch"))
    )
    assert any(c.name.endswith(".sql.derives-value") and not c.ok for c in checks)


@pytest.mark.parametrize(
    "question",
    [
        "Which customer segment had the highest refund rate last year (2025)?",
        "What was revenue by region last quarter?",
    ],
)
def test_an_online_plan_cannot_certify_an_unsupported_question(monkeypatch, question):
    gateway = ScriptedGateway(question, "SELECT COUNT(*) FROM orders", 123.0)
    outcome, _, _ = _run(monkeypatch, gateway, question)
    assert outcome.status == RunStatus.ESCALATED


def test_an_online_plan_must_agree_with_the_questions_intent(monkeypatch):
    """Planner filters for a different period than the user asked must be refused."""
    gateway = ScriptedGateway(
        "What was net revenue in Q1 for enterprise customers?",
        "SELECT COUNT(*) FROM orders",
        123.0,
    )
    # Point the model's sub-question at Q1 while the user asked for Q3.
    original = gateway.complete

    def rewrite(system: str, user: str) -> ModelResponse:
        response = original(system, user)
        if "You are the Planner" in system:
            payload = json.loads(response.text)
            payload["sub_questions"][0][
                "question"
            ] = "What was net revenue in Q1 for enterprise customers?"
            return ModelResponse(text=json.dumps(payload))
        return response

    monkeypatch.setattr(orchestrator, "OpenAICompatGateway", lambda *a, **kw: gateway)
    monkeypatch.setattr(gateway, "complete", rewrite)
    outcome, _, _ = _run(
        monkeypatch, gateway, "What was net revenue in Q3 for enterprise customers?"
    )
    assert outcome.status == RunStatus.ESCALATED


def test_a_policy_fallback_receipt_declares_its_provenance(monkeypatch):
    """A dead model must not silently seal a receipt claiming online execution."""
    from crosscheck.llm.base import ModelError
    from crosscheck.receipts import verify_receipt

    class DeadModel:
        name = "dead"
        def __init__(self, *a, **kw):
            pass

        def complete(self, system, user):
            raise ModelError("upstream down")

    monkeypatch.setattr(orchestrator, "OpenAICompatGateway", lambda *a, **kw: DeadModel())
    settings = replace(
        Settings(), model_base_url="http://dead.invalid/v1", model_fallback="policy"
    )
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(
        "What was net revenue in Q3 for enterprise customers?",
        demo_dataset(),
        pace_ms=0,
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.receipt is not None
    assert outcome.receipt.model_mode == "online-fallback"
    checks = verify_receipt(outcome.receipt, demo_dataset(), events=events)
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
    # A receipt that claims online execution despite fallback events is rejected.
    forged = outcome.receipt.model_copy(update={"model_mode": "online"}).sealed()
    forged_checks = verify_receipt(forged, demo_dataset(), events=events)
    assert any(c.name == "model.provenance" and not c.ok for c in forged_checks)


def test_online_planner_still_supports_grouped_by_segment(monkeypatch):
    """Enabling a model must not remove the documented grouped-question path."""
    from crosscheck.agents.planner import Planner
    from crosscheck.budget import Budget
    from crosscheck.dataset import demo_dataset
    from crosscheck.tools.registry import Toolbox
    from crosscheck.tools.sql import SQLSandbox

    class PlannerGateway:
        name = "fake"
        calls = 0

        def complete(self, system, user):
            self.calls += 1
            return ModelResponse(
                text=json.dumps(
                    {
                        "sub_questions": [
                            {
                                "id": "sq-1",
                                "question": user,
                                "metric": "revenue",
                                "filters": {},
                            }
                        ],
                        "success_criteria": "agree",
                    }
                )
            )

    ds = demo_dataset()
    toolbox = Toolbox(ds, SQLSandbox(ds), Budget())
    planner = Planner(PlannerGateway(), Budget(), toolbox)
    assert planner.online is True
    plan = planner.plan("What was net revenue by segment in Q3?")
    assert len(plan.sub_questions) == 3
    assert {sq.filters.get("segment") for sq in plan.sub_questions} == {
        "enterprise", "midmarket", "smb"
    }


def test_resume_cannot_bypass_the_derivation_guard(monkeypatch):
    """A crash between agreement and acceptance must not skip the provenance check."""
    from crosscheck.tools.sql import SQLSandbox

    question = "What was net revenue in Q3 for enterprise customers?"
    truth = recompute_metric(
        demo_dataset(),
        metric="revenue",
        segment="enterprise",
        start="2026-07-01",
        end="2026-09-30",
    )["value"]
    from crosscheck.agents.analyst import rigorous_revenue_sql

    sql = rigorous_revenue_sql(
        {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    )
    gateway = ScriptedGateway(question, sql, truth)
    monkeypatch.setattr(orchestrator, "OpenAICompatGateway", lambda *a, **kw: gateway)
    # Simulate a first process whose tool guard was bypassed (older version / forged
    # event log) and that died right before ACCEPTED.
    monkeypatch.setattr(SQLSandbox, "derives_value", lambda *a, **kw: True)

    settings = _settings()
    events, runs = EventStore(), RunStore()
    first = Orchestrator(settings, events, runs)
    original = first._transition

    def crash_before_accepted(ctx, facts, to):
        if to is RunStatus.ACCEPTED:
            raise RuntimeError("simulated death before ACCEPTED")
        return original(ctx, facts, to)

    first._transition = crash_before_accepted  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="simulated death"):
        first.start(question, demo_dataset(), pace_ms=0)

    # The resumed process re-runs the derivation guard; failing it refuses to certify.
    monkeypatch.undo()
    monkeypatch.setattr(orchestrator, "OpenAICompatGateway", lambda *a, **kw: gateway)
    monkeypatch.setattr(SQLSandbox, "derives_value", lambda *a, **kw: False)
    resumed = Orchestrator(settings, events, runs).resume(runs.list_runs()[0]["id"])
    assert resumed.status == RunStatus.ESCALATED
    assert resumed.answer is None


def test_an_online_plan_cannot_attach_filters_the_question_did_not_ask_for(monkeypatch):
    """Even a short sub-question label cannot carry invented filters."""
    gateway = ScriptedGateway("q1", "SELECT COUNT(*) FROM orders", 123.0)
    original = gateway.complete

    def rewrite(system: str, user: str) -> ModelResponse:
        response = original(system, user)
        if "You are the Planner" in system:
            payload = json.loads(response.text)
            payload["sub_questions"][0]["question"] = "sub-question"
            return ModelResponse(text=json.dumps(payload))
        return response

    monkeypatch.setattr(orchestrator, "OpenAICompatGateway", lambda *a, **kw: gateway)
    monkeypatch.setattr(gateway, "complete", rewrite)
    outcome, _, _ = _run(
        monkeypatch, gateway, "What was net revenue in Q3 for enterprise customers?"
    )
    assert outcome.status == RunStatus.ESCALATED
