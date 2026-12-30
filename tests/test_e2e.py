"""End-to-end: a real disputed run, a real escalation, an honest receipt."""

from __future__ import annotations

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset, demo_saas_dataset
from crosscheck.events import EventStore
from crosscheck.models import Ruling, RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore

QUESTION = "What was net revenue in Q3 for enterprise customers?"


@pytest.mark.parametrize("question", [
    "order count for status != cancelled",
    "order count for status ≠ refunded",
    "order count where region = APAC and status != cancelled",
    "net revenue where region <> EMEA",
    "order count for segment ! = enterprise",
    "order count for status is not completed",
    "order count where region ≤ NA",
    "order count for orders with status ≠ refunded",
    "order count for status = enterprise",
    "order count where region is completed",
    "order count for segment sales",
    "order count where region = LATAM",
    "how many orders have refunds?",
    "how many orders did we have with a refund?",
    "how many orders had a refund in Q3?",
    "net revenue for orders that have a refund",
    "how many orders with a refund were completed?",
    "refund rate for orders with a refund",
    "AOV for orders with refunds in EMEA",
    "revenue for customers in NA that had cancelled orders",
    "revenue from customers in APAC who had refunded orders",
    "order count for enterprise customers in Q3 with completed orders",
    "revenue for refunded customers",
    "revenue for refunded enterprise customers",
    "revenue for users in APAC refunded in Q3",
    "order count in the first and second quarters of 2026",
    "order count in the first and second quarter of 2026",
    "how many orders did we have in the first and third quarters?",
    "order count in Q1 and Q3 2026",
    "net revenue from Q2 2026 to date",
    "order count from March 2026 to now",
    "net revenue as of 2026-06-30",
    "revenue in Q2 and all year",
    "revenue for all time and Q3",
    "order count in Q2 and 2026",
    "revenue in 2026 and Q2",
    "order count in 2026 and the second quarter",
    "order count from Q2 2026",
    "order count for the latest orders",
    "revenue for all regions and EMEA",
    "revenue for EMEA and all customers",
    "order count for all orders and APAC",
    "revenue for all orders and completed orders in Q3",
    "revenue for enterprise customers and for all customers",
    "subscription revenue",
    "how much did we make in recurring revenue?",
    "MRR and revenue",
    "AOV for subscriptions",
    "what was the net value of refunds?",
    "what were net orders?",
    "how many enterprise orders and AOV?",
    "net revenue and number of completed orders",
    "net revenue and total refunds",
    "order count and total quantity",
    "revenue for first orders",
    "revenue for refunded items",
    "net revenue for mid customers",
    "net revenue for consumer customers",
    "net revenue EMEA_orders",
    "net revenue refunded_orders",
    "order count in the first\u200bquarter of 2026",
    "net revenue for 東京 customers",
])
def test_unbound_constraint_stops_before_publication(question):
    _assert_refused_before_publication(question)


def _assert_refused_before_publication(question):
    events, runs = EventStore(), RunStore()
    outcome, = Orchestrator(Settings(), events, runs).start_all(question, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None
    assert runs.get_receipt(outcome.run_id) is None
    log = events.read(outcome.run_id)
    assert not any(e.type == "receipt.issued" for e in log)
    assert next(e for e in log if e.type == "run.escalated").payload["attempts"] == 0


@pytest.mark.parametrize("separator", ["; ", ", ", " & ", " and ", ". "])
@pytest.mark.parametrize("left,right", [
    ("net revenue Q3", "net revenue 2026"),
    ("net revenue Q3 enterprise", "all"),
    ("net revenue Q3 for enterprise customers", "EMEA customers"),
    ("net revenue Q3 EMEA", "enterprise"),
    ("net revenue Q3", "sales Q3 enterprise"),
])
def test_unmapped_scope_has_no_receipt(left, separator, right):
    _assert_refused_before_publication(left + separator + right)


@pytest.mark.parametrize("question", [
    "net revenue Q3 net revenue 2026",
    "net revenue Q3 & AOV & revenue 2026",
    "AOV Q3; average order value Q3 for enterprise",
    "net revenue Q3 enterprise & any",
    "net revenue Q3 enterprise & customers",
    "net revenue Q3 enterprise: all",
    "net revenue Q3 & all",
    "net revenue Q3; EMEA",
    "net revenue Q3 and enterprise",
    "net revenue Q3 and enterprise customers",
    "net revenue Q3 & all orders",
    "net revenue Q3, 2026",
    "net revenue Q3; 2026",
    "net revenue Q3 all, enterprise",
    "net revenue Q3 for enterprise customers or EMEA customers",
    "net revenue Q3 for orders without refunds",
    "net revenue Q3 for orders with refunds",
])
def test_ambiguous_request_has_no_receipt(question):
    _assert_refused_before_publication(question)


@pytest.mark.parametrize(("question", "value"), [
    ("net revenue Q3 enterprise", 97653.58),
    ("net revenue Q3 enterprise & enterprise", 97653.58),
    ("net revenue Q3 2026", 293481.35),
    ("net revenue 2026", 1012645.27),
    ("net revenue Q3 EMEA", 110155.17),
    ("AOV Q3 enterprise", 1775.52),
    ("net revenue Q3 for enterprise customers in EMEA", 39032.46),
    ("net revenue for mid‑market customers", 413120.13),
    ("net revenue for mid–market customers", 413120.13),
    ("net revenue for mid  market customers", 413120.13),
    ("net revenue for small‑business customers", 319318.30),
    ("order count where region = APAC and status = cancelled", 18),
    ("order count for status = cancelled", 39),
    ("how many completed orders in Q3?", 140),
    ("number of refunded orders in Q3", 18),
    ("how many enterprise orders?", 170),
    ("order count from 2026-03-12 until 2026-06-30", 183),
])
def test_audit_controls_match_demo_csv(question, value):
    events, data = EventStore(), demo_dataset()
    outcome = Orchestrator(Settings(), events, RunStore()).start(question, data, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer.value == value
    assert all(c.ok for c in verify_receipt(outcome.receipt, data, events=events))


@pytest.mark.parametrize("question", [
    "net revenue Q3 for refunded orders", "net revenue for refunded orders in Q3 2026",
])
def test_refunded_orders_bind_status(question):
    data = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(question, data, pace_ms=0)
    assert outcome.answer.value == 18000.86
    assert outcome.receipt.filters["status"] == "refunded"
    assert all(c.ok for c in verify_receipt(outcome.receipt, data))


@pytest.mark.parametrize("question,unmapped", [
    ("net revenue Q3", "net revenue Q3; net revenue 2026"),
    ("net revenue Q3 enterprise", "net revenue Q3 enterprise & all"),
    ("net revenue Q3 enterprise EMEA",
     "net revenue Q3 for enterprise customers and EMEA customers"),
])
def test_replay_rejects_unmapped_scope(question, unmapped):
    data = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(question, data, pace_ms=0)
    bad = outcome.receipt.model_copy(update={"question": unmapped}).sealed()
    assert any(c.name == "question.binds-metric" and not c.ok for c in verify_receipt(bad, data))


@pytest.mark.parametrize("question", [
    "order count for customers who had refunded orders",
    "What was the order count for customers who had refunded orders?",
    "order count for customers with refunded orders",
    "order count for customers (with refunded orders)",
    "order count for customers—with refunded orders",
    "order count for customers（with refunded orders）",
    "order count for customers, [whose orders were refunded]",
    "order count for enterprise customers • who had refunded orders",
    "order count for customers\u200bwith refunded orders",
    "order count for customers\u2060with refunded orders",
    "order count for customers_with refunded orders",
    "order count for accounts–having refunds",
    "order count for users: with refunds",
    "order count for enterprise customers that placed completed orders",
    "number of orders belonging to customers with refunds",
    "order count in Q3 ２０２５",
    "order count in Q3 ٢٠٢٥",
    "order count in Q3 २०२५",
    "order count in Q3 ২০২৫",
    "order count in Q3 ๒๐๒๕",
    "order count in Q٣ 2०٢５",
    "order count in Q3 _٢٠٢٥",
    "order count in Q3 ٢٠٢٥_",
    "order count in _Q٣ ٢٠٢٦",
    "order count from (٢٠٢٦-٠٥-٠٤)",
    "order count on ٢٠٢٥-٠٥-٠٤",
    "order count in Q3 2025",
])
def test_unsupported_cohort_or_empty_quarter_has_no_receipt(question):
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(question, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None
    assert runs.get_receipt(outcome.run_id) is None
    kinds = {e.type for e in events.read(outcome.run_id)}
    assert kinds.isdisjoint({"verdict.rendered", "receipt.issued"})


@pytest.mark.parametrize(("scope", "count"), [
    ("from 2026-03-12", 516),
    ("since 2026-03-12", 516),
    ("until 2026-03-12", 107),
    ("before 2026-03-12", 104),
    ("after 2026-03-12", 513),
    ("on ２０２６-０３-１２", 3),
    ("in Ｑ３ ２０２６", 169),
    ("in Q3 2026", 169),
    ("in Q३ ٢٠٢٦", 169),
    ("on ٢٠٢٦-٠٥-٠٤", 4),
    ("after २०२६-०५-०४", 421),
    ("for refunded orders", 63),
])
def test_order_count_scope_matches_demo_csv(scope, count):
    # Independent counts from orders.csv created_at and status.
    dataset = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        f"order count {scope}", dataset, pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer.value == count
    assert all(check.ok for check in verify_receipt(outcome.receipt, dataset))


@pytest.mark.parametrize("question", [
    "What was average customer revenue in Q3 for enterprise customers?",
    "Average net revenue",
    "mean revenue in Q3",
    "net revenue per customer",
    "net revenue per order",
    "revenue for each customer",
    "average order count",
    "average refund rate",
    "average revenue and average order value in Q3",
    "How much on average did we make in Q3?",
    "revenue (per-customer)",
    "average_net revenue",
    "net revenue per enterprise customer",
    "revenue for every customer",
    "net revenue/customer",
    "revenue ÷ order count",
])
def test_unbound_average_requests_clarification_without_receipt(question):
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(question, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None
    assert runs.get_receipt(outcome.run_id) is None
    refusal = next(e for e in events.read(outcome.run_id) if e.type == "run.escalated")
    assert "per customer or per order?" in refusal.payload["reason"]


@pytest.mark.parametrize("question", [
    "count of customers by revenue",
    "customer count and revenue",
    "sum of average order value",
    "total refund rate",
    "number of customers and revenue in Q3",
])
def test_unbound_aggregation_has_no_receipt(question):
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        question, demo_dataset(), pace_ms=0
    )
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None


@pytest.mark.parametrize(("metric", "value"), [
    ("total net revenue", 97653.58),
    ("average order value", 1775.52),
])
def test_enterprise_q3_aggregation_matches_demo_csv(metric, value):
    # Net line items less refunds across 55 orders from 43 distinct customers.
    dataset = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        f"What was {metric} in Q3 for enterprise customers?", dataset, pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer.value == value
    assert all(check.ok for check in verify_receipt(outcome.receipt, dataset))


@pytest.fixture(scope="module")
def finished():
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    outcome = orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    return orchestrator, outcome, events, runs


def test_the_run_is_verified(finished):
    _, outcome, _, _ = finished
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None
    assert outcome.answer.confidence == "verified"
    assert outcome.answer.value == pytest.approx(97653.58, abs=0.01)
    assert outcome.answer.attempts == 2
    assert outcome.receipt is not None


def test_the_run_actually_disputed_and_retried(finished):
    _, outcome, events, _ = finished
    kinds = [e.type for e in events.read(outcome.run_id)]
    assert "verdict.rendered" in kinds
    verdicts = [
        e.payload["kind"] for e in events.read(outcome.run_id) if e.type == "verdict.rendered"
    ]
    assert verdicts == ["DISPUTED", "ACCEPTED"]
    assert kinds.count("retry.requested") == 1
    assert "adjudication.ruled" in kinds


def test_the_event_chain_is_intact(finished):
    _, outcome, events, _ = finished
    assert events.verify_chain(outcome.run_id) is True


def test_the_receipt_reverifies(finished):
    _, outcome, _, _ = finished
    checks = verify_receipt(outcome.receipt, demo_dataset())
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
    assert {c.name for c in checks} >= {"seal", "dataset", "answer"}


def test_receipt_issued_event_carries_assurance_and_model_mode():
    events = EventStore()
    runs = RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "What was net revenue in Q3 for enterprise customers?", demo_dataset(), pace_ms=0
    )
    issued = next(e for e in events.read(outcome.run_id) if e.type == "receipt.issued")
    assert issued.payload["assurance"] == "same-snapshot"
    assert issued.payload["external_truth"] is False
    assert issued.payload["model_mode"] == "offline-policy"


def test_relative_periods_resolve_against_dataset_dates_and_bind_in_receipt():
    from crosscheck.tools.recompute import recompute_metric

    dataset = demo_dataset()
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "What was net revenue last quarter?", dataset, pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    expected = recompute_metric(
        dataset, metric="revenue", start="2026-07-01", end="2026-09-30"
    )["value"]
    assert outcome.answer is not None and outcome.answer.value == pytest.approx(expected, abs=0.01)
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    assert receipt.filters == {"start": "2026-07-01", "end": "2026-09-30"}
    from crosscheck.receipts import verify_receipt

    checks = verify_receipt(receipt, dataset, events=events)
    failed = [f"{check.name}: {check.detail}" for check in checks if not check.ok]
    assert not failed, failed


def test_the_receipt_proves_the_correction(finished):
    """A receipt is evidence of the fix, not just of the answer."""
    _, outcome, _, _ = finished
    receipt = outcome.receipt
    assert len(receipt.rejected_steps) == 2  # the wrong SQL and the independent value
    assert receipt.rejected_steps[0].value == pytest.approx(115722.63, abs=0.01)
    assert receipt.rulings and receipt.rulings[0].culprit == "analyst"
    checks = verify_receipt(receipt, demo_dataset())
    assert any(c.name.startswith("rejected[") for c in checks)
    assert all(c.ok for c in checks)


def test_the_receipt_rejects_a_tampered_rejected_step(finished):
    _, outcome, _, _ = finished
    receipt = outcome.receipt
    bad = receipt.model_copy(deep=True)
    bad.rejected_steps[0].value = 1.0
    bad = bad.sealed()
    checks = verify_receipt(bad, demo_dataset())
    assert not all(c.ok for c in checks)


def test_a_receipt_with_an_unknown_method_fails(finished):
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.steps[0].method = "telepathy"
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(check.name.endswith(".method") and not check.ok for check in checks)


def test_a_receipt_with_a_broken_query_fails(finished):
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.steps[0].inputs["sql"] = "SELECT * FROM does_not_exist"
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any("query failed" in check.detail for check in checks)


def test_the_receipt_rejects_a_different_dataset(finished):
    _, outcome, _, _ = finished
    checks = verify_receipt(outcome.receipt, demo_dataset(seed=55))
    assert not all(c.ok for c in checks)


def test_order_count_run_disputes_and_accepts():
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    outcome = orchestrator.start(
        "How many orders were there in Q3 for enterprise customers?", demo_dataset(), pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None
    assert outcome.answer.value == 55
    assert outcome.answer.display == "55 orders"
    assert outcome.answer.attempts == 2
    verdicts = [
        e.payload["kind"] for e in events.read(outcome.run_id) if e.type == "verdict.rendered"
    ]
    assert verdicts == ["DISPUTED", "ACCEPTED"]
    assert all(c.ok for c in verify_receipt(outcome.receipt, demo_dataset()))


def test_model_failure_degrades_to_the_policy_and_is_recorded():
    from crosscheck.llm.base import ModelError, ModelResponse

    class FailingGateway:
        name = "failing"

        def complete(self, system: str, user: str) -> ModelResponse:
            raise ModelError("upstream 503")

    events, runs = EventStore(), RunStore()
    settings = Settings(model_base_url="http://failing.invalid/v1", model_fallback="policy")
    orchestrator = Orchestrator(settings, events, runs)
    orchestrator._gateway = lambda: FailingGateway()  # type: ignore[method-assign]
    outcome = orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)

    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None and outcome.answer.value == pytest.approx(97653.58, abs=0.01)
    kinds = [e.type for e in events.read(outcome.run_id)]
    assert "model.fallback" in kinds
    assert "model.called" not in kinds


def test_resume_after_a_crash_completes_and_verifies():
    """Kill the run mid-challenge, then resume from the event log."""
    class Crash(BaseException):
        """Stands in for the process being killed: no exception handler runs."""

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_retries=2), events, runs)
    original_deps = orchestrator._deps
    state = {"crashed": False}

    def flaky_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.verifier.challenge

        def challenge(*args, **kwargs):
            if not state["crashed"]:
                state["crashed"] = True
                raise Crash("simulated process death")
            return real(*args, **kwargs)

        deps.verifier.challenge = challenge
        return deps

    orchestrator._deps = flaky_deps  # type: ignore[method-assign]
    with pytest.raises(Crash):
        orchestrator.start(QUESTION, demo_dataset())
    run_id = runs.list_runs()[0]["id"]
    assert runs.get_run(run_id)["status"] not in {"COMPLETED", "FAILED"}

    resumed = Orchestrator(Settings(max_retries=2), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.answer is not None
    assert resumed.answer.value == pytest.approx(97653.58, abs=0.01)
    assert all(c.ok for c in verify_receipt(resumed.receipt, demo_dataset()))


def test_mrr_run_disputes_and_accepts():
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "What is the current MRR for enterprise accounts?", demo_saas_dataset(), pace_ms=0
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None
    assert outcome.answer.display.startswith("$")
    assert outcome.answer.attempts == 2
    verdicts = [
        e.payload["kind"] for e in events.read(outcome.run_id) if e.type == "verdict.rendered"
    ]
    assert verdicts == ["DISPUTED", "ACCEPTED"]
    assert all(c.ok for c in verify_receipt(outcome.receipt, demo_saas_dataset()))


def test_agreement_is_accepted_on_the_first_attempt():
    """Without the join hazard the protocol must NOT manufacture a dispute."""
    dataset = demo_dataset()
    clean = type(dataset)(
        name="no-refunds",
        tables={**dataset.tables, "refunds": []},
        columns={"refunds": ["refund_id", "order_id", "amount", "reason", "status"]},
    )
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(QUESTION, clean, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None and outcome.answer.attempts == 1
    verdicts = [
        e.payload["kind"] for e in events.read(outcome.run_id) if e.type == "verdict.rendered"
    ]
    assert verdicts == ["ACCEPTED"]
    assert all(c.ok for c in verify_receipt(outcome.receipt, clean))


def test_exhausted_retries_escalate_without_an_answer():
    from crosscheck.agents.verifier import Challenged

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_retries=1), events, runs)
    original_deps = orchestrator._deps

    def lying_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.verifier.challenge

        def challenge(sub_question, proposal):
            result = real(sub_question, proposal)
            return Challenged(
                challenge=result.challenge.model_copy(
                    update={"agrees": False, "value": result.challenge.value + 1000}
                ),
                evidence=result.evidence,
            )

        deps.verifier.challenge = challenge
        return deps

    orchestrator._deps = lying_deps  # type: ignore[method-assign]
    outcome = orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None
    assert runs.get_receipt(outcome.run_id) is None
    assert "run.escalated" in [e.type for e in events.read(outcome.run_id)]


def test_unactionable_ruling_escalates():
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_retries=2), events, runs)
    original_deps = orchestrator._deps

    def unsure_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        deps.adjudicator.adjudicate = lambda *a, **k: Ruling(
            culprit="none", critique="not decisive", actionable=False
        )
        return deps

    orchestrator._deps = unsure_deps  # type: ignore[method-assign]
    outcome = orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.receipt is None


def test_resume_reuses_a_recorded_challenge():
    """Crash after the challenge: resume must reuse it instead of asking again."""

    class Crash(BaseException):
        pass

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_retries=2), events, runs)
    original_deps = orchestrator._deps
    state = {"crashed": False}

    def crashing_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.adjudicator.adjudicate

        def adjudicate(*args, **kwargs):
            if not state["crashed"]:
                state["crashed"] = True
                raise Crash("died after the challenge")
            return real(*args, **kwargs)

        deps.adjudicator.adjudicate = adjudicate
        return deps

    orchestrator._deps = crashing_deps  # type: ignore[method-assign]
    with pytest.raises(Crash):
        orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    assert runs.get_run(run_id)["status"] == "ADJUDICATING"

    resumed = Orchestrator(Settings(max_retries=2), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.answer is not None
    assert resumed.answer.value == pytest.approx(97653.58, abs=0.01)
    assert all(c.ok for c in verify_receipt(resumed.receipt, demo_dataset()))
    # the crashed attempt's challenge was reused, not re-run
    attempt_zero = [
        event
        for event in events.read(run_id)
        if event.type == "challenge.issued" and event.payload.get("attempt") == 0
    ]
    assert len(attempt_zero) == 1


def test_resume_of_a_finished_run_returns_immediately():
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(QUESTION, demo_dataset(), pace_ms=0)
    before = len(events.read(outcome.run_id))
    resumed = Orchestrator(Settings(), events, runs).resume(outcome.run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert len(events.read(outcome.run_id)) == before  # nothing was redone


def test_resume_after_a_crash_before_the_proposal():
    class Crash(BaseException):
        pass

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_retries=2), events, runs)
    original_deps = orchestrator._deps
    state = {"crashed": False}

    def crashing_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.analyst.propose

        def propose(*args, **kwargs):
            if not state["crashed"]:
                state["crashed"] = True
                raise Crash("died in the analyst")
            return real(*args, **kwargs)

        deps.analyst.propose = propose
        return deps

    orchestrator._deps = crashing_deps  # type: ignore[method-assign]
    with pytest.raises(Crash):
        orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    run_id = runs.list_runs()[0]["id"]
    assert runs.get_run(run_id)["status"] == "PROPOSING"

    resumed = Orchestrator(Settings(max_retries=2), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.answer is not None
    assert resumed.answer.value == pytest.approx(97653.58, abs=0.01)


def test_resume_unknown_run_raises():
    events, runs = EventStore(), RunStore()
    with pytest.raises(KeyError):
        Orchestrator(Settings(), events, runs).resume("run_missing")


def test_a_failed_run_is_recorded_and_marked():
    """An exception must leave a FAILED record and a run.failed event, not a dangling run."""
    from crosscheck.agents.base import AgentError

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    original_deps = orchestrator._deps

    def broken_deps(ctx, budget):
        deps = original_deps(ctx, budget)

        def boom(*args, **kwargs):
            raise AgentError("no valid output")

        deps.planner.plan = boom
        return deps

    orchestrator._deps = broken_deps  # type: ignore[method-assign]
    with pytest.raises(AgentError):
        orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    assert runs.get_run(run_id)["status"] == "FAILED"
    assert "run.failed" in [event.type for event in events.read(run_id)]


def test_a_failure_during_resume_is_recorded():
    from crosscheck.agents.base import AgentError

    class Crash(BaseException):
        pass

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_retries=2), events, runs)
    original_deps = orchestrator._deps

    def crashing_deps(ctx, budget):
        deps = original_deps(ctx, budget)

        def crash(*args, **kwargs):
            raise Crash("dead")

        deps.adjudicator.adjudicate = crash
        return deps

    orchestrator._deps = crashing_deps  # type: ignore[method-assign]
    with pytest.raises(Crash):
        orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    run_id = runs.list_runs()[0]["id"]

    resumer = Orchestrator(Settings(max_retries=2), events, runs)

    def broken_deps(ctx, budget):
        deps = original_deps(ctx, budget)

        def broken(*args, **kwargs):
            raise AgentError("still broken")

        deps.adjudicator.adjudicate = broken
        return deps

    resumer._deps = broken_deps  # type: ignore[method-assign]
    with pytest.raises(AgentError):
        resumer.resume(run_id)
    assert runs.get_run(run_id)["status"] == "FAILED"
    assert [e.type for e in events.read(run_id)].count("run.failed") == 1


def test_budget_exhaustion_escalates_without_an_answer():
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_tool_calls=1), events, runs)
    outcome = orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None
    assert outcome.receipt is None
    types = [e.type for e in events.read(outcome.run_id)]
    assert "budget.exhausted" in types
    assert "run.escalated" in types
    assert runs.get_receipt(outcome.run_id) is None


def test_run_record_is_projected(finished):
    _, outcome, _, runs = finished
    record = runs.get_run(outcome.run_id)
    assert record is not None
    assert record["status"] == RunStatus.COMPLETED.value
    assert record["dataset"] == "demo-warehouse-54"
    assert runs.get_answer(outcome.run_id) is not None
    assert len(runs.claims_for(outcome.run_id)) >= 3


def test_an_unsupported_question_escalates_instead_of_guessing():
    """A question that names no verifiable metric must be refused, not answered as revenue."""
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "Which customer segment had the highest refund rate last year?", demo_dataset()
    )
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None
    assert outcome.receipt is None
    types = [e.type for e in events.read(outcome.run_id)]
    assert "run.escalated" in types
    assert "claim.proposed" not in types  # it never ran a query


def test_a_multi_sub_question_plan_is_refused_not_truncated():
    """_drive would silently verify only the first sub-question; refuse instead."""
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    original_deps = orchestrator._deps

    def two_part_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.planner.plan

        def plan(question):
            single = real(question)
            first = single.sub_questions[0]
            second = first.model_copy(update={"id": "sq-2"})
            return single.model_copy(update={"sub_questions": [first, second]})

        deps.planner.plan = plan
        return deps

    orchestrator._deps = two_part_deps  # type: ignore[method-assign]
    outcome = orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.ESCALATED
    escalated = [e for e in events.read(outcome.run_id) if e.type == "run.escalated"]
    assert escalated and "one sub-question" in escalated[0].payload["reason"]


def test_a_receipt_with_a_bad_recompute_input_fails_cleanly(finished):
    """A mismatch must be a FAIL check, never a traceback."""
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.steps[1].inputs = {"metric": "mrr"}  # the warehouse has no accounts table
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(not check.ok for check in checks)
    assert any("recompute failed" in check.detail or "hash" in check.name for check in checks)


def test_receipt_with_rejected_steps_must_carry_rulings(finished):
    _, outcome, _, _ = finished
    stripped = outcome.receipt.model_copy(deep=True)
    stripped.rulings = []
    checks = verify_receipt(stripped.sealed(), demo_dataset())
    ruling_check = next(check for check in checks if check.name == "rulings")
    assert ruling_check.ok is False


def test_cli_verify_can_check_the_event_digest(tmp_path, capsys):
    from crosscheck.cli import main

    db = str(tmp_path / "cli.db")
    events, runs = EventStore(db), RunStore(db)
    outcome = Orchestrator(Settings(db_path=db), events, runs).start(QUESTION, demo_dataset())
    assert outcome.receipt is not None
    receipt_file = tmp_path / "receipt.json"
    receipt_file.write_text(outcome.receipt.model_dump_json())

    assert main(["verify", str(receipt_file), "--dataset", "data/demo", "--db", db]) == 0
    assert "events_hash" in capsys.readouterr().out

    tampered = outcome.receipt.model_copy(update={"events_hash": "0" * 64})
    receipt_file.write_text(tampered.model_dump_json())
    assert main(["verify", str(receipt_file), "--dataset", "data/demo", "--db", db]) == 1


def test_a_forged_receipt_without_the_independent_method_fails(finished):
    """A receipt that keeps only the SQL step must not verify, even if resealed."""
    _, outcome, _, _ = finished
    forged = outcome.receipt.model_copy(deep=True)
    forged.steps = [forged.steps[0]]
    forged.rejected_steps = []
    forged.rulings = []
    checks = verify_receipt(forged.sealed(), demo_dataset())
    assert not all(c.ok for c in checks)
    assert any(c.name == "methods" and not c.ok for c in checks)


def test_a_receipt_whose_accepted_methods_disagree_fails(finished):
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.steps[0].value = bad.steps[1].value + 10
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(c.name == "agreement" and not c.ok for c in checks)


def test_a_receipt_whose_rejected_attempt_agrees_fails(finished):
    """A 'correction' that never disagreed proves nothing."""
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    for step in bad.rejected_steps:
        step.value = bad.answer.value
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(c.name == "rejected.disagrees" and not c.ok for c in checks)


def test_aov_run_disputes_and_accepts():
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    outcome = orchestrator.start(
        "What was the average order value for enterprise customers in Q3?",
        demo_dataset(),
        pace_ms=0,
    )
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None
    assert outcome.answer.attempts == 2
    verdicts = [
        e.payload["kind"] for e in events.read(outcome.run_id) if e.type == "verdict.rendered"
    ]
    assert verdicts == ["DISPUTED", "ACCEPTED"]
    assert all(c.ok for c in verify_receipt(outcome.receipt, demo_dataset()))


def test_resume_keeps_the_rejected_attempt_in_the_receipt():
    """A crash before the retry must not erase the correction from the receipt."""
    class Crash(BaseException):
        """Stands in for the process being killed: no exception handler runs."""

    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(max_retries=2), events, runs)
    original_deps = orchestrator._deps
    state = {"calls": 0}

    def flaky_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.analyst.propose

        def propose(*args, **kwargs):
            state["calls"] += 1
            if state["calls"] == 2:
                raise Crash("simulated death before the retry")
            return real(*args, **kwargs)

        deps.analyst.propose = propose
        return deps

    orchestrator._deps = flaky_deps  # type: ignore[method-assign]
    with pytest.raises(Crash):
        orchestrator.start(QUESTION, demo_dataset())
    run_id = runs.list_runs()[0]["id"]

    resumed = Orchestrator(Settings(max_retries=2), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.receipt is not None
    assert len(resumed.receipt.rejected_steps) == 2
    assert resumed.receipt.rulings
    assert all(c.ok for c in verify_receipt(resumed.receipt, demo_dataset()))


def test_the_receipt_seal_catches_a_change_no_re_execution_would(finished):
    """The seal covers fields re-execution cannot see, like the question."""
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.question = "A different question entirely"
    checks = verify_receipt(bad, demo_dataset())
    assert any(c.name == "seal" and not c.ok for c in checks)
    assert any(c.name == "question.binds-metric" and not c.ok for c in checks)
    assert all(
        c.ok for c in checks if c.name not in {"seal", "question.binds-metric"}
    )


def test_the_receipt_pins_the_dataset_identity(finished):
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.dataset_sha256 = "0" * 64
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(c.name == "dataset" and not c.ok for c in checks)
    assert all(c.ok for c in checks if c.name != "dataset")


def test_the_receipt_checks_artifact_hashes_not_only_values(finished):
    """A step can carry the right value and the wrong artifact hash."""
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.steps[0].artifact_sha256 = "0" * 64
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(c.name == "accepted[0].sql.hash" and not c.ok for c in checks)
    assert all(c.ok for c in checks if not c.name.endswith(".hash"))


def test_a_receipt_names_the_exact_business_definition_it_certified(finished):
    """An auditor must see which definition of revenue the receipt certified."""
    _, outcome, _, _ = finished
    assert outcome.receipt is not None
    assert outcome.receipt.definition == "revenue:booked-all-statuses-v1"
    bad = outcome.receipt.model_copy(
        update={"definition": "revenue:completed-only-v1"}
    ).sealed()
    checks = verify_receipt(bad, demo_dataset())
    assert any(c.name == "definition.bound" and not c.ok for c in checks)


def test_a_receipt_cannot_be_rebound_to_a_different_question(finished):
    """The sealed question must parse to the receipt's metric and filters."""
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(
        update={"question": "How many orders were there in Q1?"}
    ).sealed()
    checks = verify_receipt(bad, demo_dataset())
    assert any(c.name == "question.binds-metric" and not c.ok for c in checks)


def test_a_period_with_no_data_is_not_certified_as_zero():
    """An empty result set is 'no data', not a verified $0.00."""
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "What was net revenue in Q4 2025?", demo_dataset(), pace_ms=0
    )
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None
    escalated = [e for e in events.read(outcome.run_id) if e.type == "run.escalated"]
    assert escalated and "no data" in escalated[0].payload["reason"].lower()


def test_a_corrected_claim_uses_the_metric_itself():
    from crosscheck.models import Proposal
    from crosscheck.orchestrator import corrected_proposal

    proposal = Proposal(claim="Net revenue is $1.00", value=1.0, sql="SELECT 1")
    assert corrected_proposal(proposal, "order_count", 55).claim == "Order count is 55"
    assert (
        corrected_proposal(proposal, "aov", 12.5).claim == "Average order value is $12.50"
    )
    assert corrected_proposal(proposal, "revenue", 97653.58).claim == "Net revenue is $97,653.58"


def test_a_resumed_adjudication_gets_the_recorded_sql_result():
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    outcome = orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)
    recorded = orchestrator._sql_result_from(events.read(outcome.run_id))
    assert recorded.sql.startswith("WITH")  # the retry's pre-aggregated query
    assert recorded.columns and recorded.rows
    assert recorded.row_count == len(recorded.rows)


def test_a_multi_part_question_runs_every_part():
    """Each part of a plan gets its own verified run - never a silent truncation."""
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    original_deps = orchestrator._deps

    def two_part_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.planner.plan

        def plan(question):
            single = real(question)
            first = single.sub_questions[0]
            second = first.model_copy(
                update={
                    "id": "sq-2",
                    "question": "How many orders were there in Q3 for enterprise customers?",
                    "metric": "order_count",
                }
            )
            return single.model_copy(update={"sub_questions": [first, second]})

        deps.planner.plan = plan
        return deps

    orchestrator._deps = two_part_deps  # type: ignore[method-assign]
    outcomes = orchestrator.start_all(QUESTION, demo_dataset(), pace_ms=0)

    assert len(outcomes) == 2
    assert outcomes[0].run_id != outcomes[1].run_id
    assert outcomes[0].answer is not None
    assert outcomes[0].answer.value == pytest.approx(97653.58, abs=0.01)
    assert outcomes[1].answer is not None
    assert outcomes[1].answer.value == 55
    for outcome in outcomes:
        assert outcome.status is RunStatus.COMPLETED
        assert outcome.receipt is not None
        # a part is labelled as such: its number is not the whole answer
        assert "(part " in outcome.answer.display
        assert all(c.ok for c in verify_receipt(outcome.receipt, demo_dataset()))


def test_an_unverifiable_part_does_not_suppress_the_rest():
    """Part 2 cannot be checked on this dataset; part 3 must still run."""
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    original_deps = orchestrator._deps

    def three_part_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.planner.plan

        def plan(question):
            single = real(question)
            first = single.sub_questions[0]
            impossible = first.model_copy(
                update={"id": "sq-2", "question": "What was MRR?", "metric": "mrr"}
            )
            last = first.model_copy(
                update={
                    "id": "sq-3",
                    "question": "How many orders were there in Q3 for enterprise customers?",
                    "metric": "order_count",
                }
            )
            return single.model_copy(update={"sub_questions": [first, impossible, last]})

        deps.planner.plan = plan
        return deps

    orchestrator._deps = three_part_deps  # type: ignore[method-assign]
    outcomes = orchestrator.start_all(QUESTION, demo_dataset(), pace_ms=0)

    assert len(outcomes) == 3
    assert outcomes[0].status is RunStatus.COMPLETED
    assert outcomes[1].status is RunStatus.ESCALATED
    assert outcomes[1].answer is None
    assert outcomes[2].status is RunStatus.COMPLETED
    assert outcomes[2].answer is not None and outcomes[2].answer.value == 55


def test_a_receipt_can_be_signed_with_a_key():
    """A receipt signed with a key cannot be resealed by someone without it."""
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(receipt_key="s3cret"), events, runs).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    receipt = outcome.receipt
    assert receipt.signature
    assert receipt.receipt_hash

    good = verify_receipt(receipt, demo_dataset(), key="s3cret")
    assert any(c.name == "signature" and c.ok for c in good)
    assert all(c.ok for c in good)

    wrong = verify_receipt(receipt, demo_dataset(), key="not-the-key")
    assert any(c.name == "signature" and not c.ok for c in wrong)

    no_key = verify_receipt(receipt, demo_dataset())
    assert any(c.name == "signature" and not c.ok for c in no_key)

    # Tampering and resealing keeps the old signature: the seal passes, the signature does not.
    bad = receipt.model_copy(deep=True)
    bad.answer.display = "a different number"
    bad = bad.sealed()
    checks = verify_receipt(bad, demo_dataset(), key="s3cret")
    assert any(c.name == "signature" and not c.ok for c in checks)


def test_an_unsigned_receipt_has_no_signature_check(finished):
    _, outcome, _, _ = finished
    assert outcome.receipt.signature == ""
    assert not any(c.name == "signature" for c in verify_receipt(outcome.receipt, demo_dataset()))


def test_the_offline_planner_splits_a_compound_question():
    """'revenue and order count' must not silently become just one of them."""
    from crosscheck.agents.planner import Planner
    from crosscheck.budget import Budget
    from crosscheck.tools.registry import Toolbox
    from crosscheck.tools.sql import SQLSandbox

    dataset = demo_dataset()
    planner = Planner(None, Budget(), Toolbox(dataset, SQLSandbox(dataset), Budget()))
    plan = planner.plan(
        "What was net revenue and order count in Q3 for enterprise customers?"
    )
    assert [sq.metric for sq in plan.sub_questions] == ["revenue", "order_count"]
    assert all(sq.filters.get("segment") == "enterprise" for sq in plan.sub_questions)
    assert all(sq.filters.get("start") == "2026-07-01" for sq in plan.sub_questions)


@pytest.mark.parametrize("request_text", [
    "net revenue for all customers and average order value for enterprise customers in Q3",
    "net revenue for enterprise customers and average order value for all customers in Q3",
    "net revenue for all orders and order count for completed orders in Q3",
    "net revenue for completed orders and order count for refunded orders in Q3",
    "net revenue in Q2 and average order value in Q3",
    "net revenue in 2026 and average order value in Q3 2026",
    "2026 net revenue and average order value in Q3 2026",
    "net revenue for all time and average order value in Q3",
    "enterprise net revenue and average order value for all customers in Q3",
    "enterprise net revenue and average order value for completed orders in Q3",
    "net revenue for all regions and order count for EMEA in Q3",
    "net revenue for enterprise customers and order count for completed orders in Q3",
    "net revenue and enterprise average order value in Q3",
])
def test_mixed_compound_scope_refused_before_publication(request_text):
    events = EventStore()
    outcome, = Orchestrator(Settings(), events, RunStore()).start_all(
        f"What was {request_text}?", demo_dataset(), pace_ms=0,
    )
    assert outcome.status is RunStatus.ESCALATED
    assert outcome.answer is None and outcome.receipt is None
    log = events.read(outcome.run_id)
    assert not any(event.type == "receipt.issued" for event in log)
    escalation, = [event for event in log if event.type == "run.escalated"]
    assert escalation.payload["attempts"] == 0
    assert escalation.payload["reason"]


@pytest.mark.parametrize(("request_text", "expected"), [
    ("total net revenue and average order value for enterprise customers in Q3",
     [97653.58, 1775.52]),
    ("net revenue for enterprise customers and average order value for enterprise customers in Q3",
     [97653.58, 1775.52]),
    ("net revenue and average order value for all enterprise customers in Q3", [97653.58, 1775.52]),
    ("net revenue for all customers and average order value for all customers in Q3",
     [293481.35, 1736.58]),
])
def test_shared_compound_scope_reverifies(request_text, expected):
    dataset = demo_dataset()
    outcomes = Orchestrator(Settings(), EventStore(), RunStore()).start_all(
        f"What was {request_text}?", dataset, pace_ms=0,
    )
    assert [o.answer.value for o in outcomes] == pytest.approx(expected)
    for outcome in outcomes:
        assert all(check.ok for check in verify_receipt(outcome.receipt, dataset))


def test_a_compound_question_answers_both_parts():
    events, runs = EventStore(), RunStore()
    outcomes = Orchestrator(Settings(), events, runs).start_all(
        "What was net revenue and order count in Q3 for enterprise customers?",
        demo_dataset(),
        pace_ms=0,
    )
    assert len(outcomes) == 2
    assert outcomes[0].answer is not None
    assert outcomes[0].answer.value == pytest.approx(97653.58, abs=0.01)
    assert outcomes[1].answer is not None
    assert outcomes[1].answer.value == 55
    for outcome in outcomes:
        assert outcome.status is RunStatus.COMPLETED


def test_a_compound_question_with_a_status_filter():
    """Two parts, one status filter, and every value checked against the raw rows."""
    dataset = demo_dataset()
    events, runs = EventStore(), RunStore()
    outcomes = Orchestrator(Settings(), events, runs).start_all(
        "What was net revenue and order count for completed orders in Q3?",
        dataset,
        pace_ms=0,
    )

    start, end = "2026-07-01", "2026-09-30"
    order_ids = {
        o["order_id"]
        for o in dataset.table("orders")
        if o["status"] == "completed" and start <= o["created_at"] <= end
    }
    item_ids = {i["order_id"] for i in dataset.table("order_items")}
    expected_count = len(order_ids & item_ids)
    expected_revenue = round(
        sum(
            i["qty"] * i["unit_price"]
            for i in dataset.table("order_items")
            if i["order_id"] in order_ids
        )
        - sum(
            r["amount"] for r in dataset.table("refunds") if r["order_id"] in order_ids
        ),
        2,
    )

    assert len(outcomes) == 2
    assert outcomes[0].answer is not None
    assert outcomes[0].answer.value == pytest.approx(expected_revenue, abs=0.01)
    assert outcomes[1].answer is not None
    assert outcomes[1].answer.value == expected_count
    for outcome in outcomes:
        assert outcome.status is RunStatus.COMPLETED


class SimulatedCrash(BaseException):
    """Stands in for the process being killed: no exception handler runs."""


def _crash_on_transition(orchestrator, target, after: bool = False):
    original = orchestrator._transition

    def transition(ctx, facts, to):
        if to is target and not after:
            raise SimulatedCrash(f"simulated death before {to.value}")
        result = original(ctx, facts, to)
        if to is target:
            raise SimulatedCrash(f"simulated death after {to.value}")
        return result

    orchestrator._transition = transition  # type: ignore[method-assign]


def test_resume_from_executing_completes():
    events, runs = EventStore(), RunStore()
    first = Orchestrator(Settings(), events, runs)
    _crash_on_transition(first, RunStatus.EXECUTING)
    with pytest.raises(SimulatedCrash):
        first.start(QUESTION, demo_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    resumed = Orchestrator(Settings(), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.receipt is not None
    assert all(c.ok for c in verify_receipt(resumed.receipt, demo_dataset()))


def _agreeing_dataset():
    from crosscheck.dataset import Dataset

    return Dataset(
        name="agreeing",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01"},
                {"order_id": "O-2", "segment": "smb", "created_at": "2026-01-02"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-2", "qty": 1, "unit_price": 20.0},
            ],
            "refunds": [
                {"order_id": "O-1", "amount": 2.0},
                {"order_id": "O-2", "amount": 5.0},
            ],
        },
    )


def test_resume_after_the_challenge_agrees_accepts(tmp_path):
    # Persist the dataset so resume loads the same rows the first process used.
    _agreeing_dataset().write_csvs(tmp_path)
    settings = Settings(dataset_path=str(tmp_path))
    events, runs = EventStore(), RunStore()
    first = Orchestrator(settings, events, runs)
    _crash_on_transition(first, RunStatus.ACCEPTED)
    with pytest.raises(SimulatedCrash):
        first.start("What was net revenue?", _agreeing_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    resumed = Orchestrator(settings, events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.answer is not None
    assert resumed.answer.value == pytest.approx(23.0)


def test_resume_after_acceptance_seals_the_receipt():
    """Crashing between ACCEPTED and sealing must resume cleanly, not violate."""
    events, runs = EventStore(), RunStore()
    first = Orchestrator(Settings(), events, runs)
    original = first._emit

    def crash(ctx, kind, actor, payload):
        if kind == "verdict.rendered" and payload.get("kind") == "ACCEPTED":
            raise SimulatedCrash("died after acceptance")
        return original(ctx, kind, actor, payload)

    first._emit = crash  # type: ignore[method-assign]
    with pytest.raises(SimulatedCrash):
        first.start(QUESTION, demo_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    resumed = Orchestrator(Settings(), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.answer is not None
    assert resumed.receipt is not None
    assert all(c.ok for c in verify_receipt(resumed.receipt, demo_dataset()))


def test_resume_before_escalation_escalates_cleanly():
    events, runs = EventStore(), RunStore()
    first = Orchestrator(Settings(max_retries=0), events, runs)
    _crash_on_transition(first, RunStatus.ESCALATED)
    with pytest.raises(SimulatedCrash):
        first.start(QUESTION, demo_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    resumed = Orchestrator(Settings(max_retries=0), events, runs).resume(run_id)
    assert resumed.status is RunStatus.ESCALATED
    assert resumed.answer is None


def test_resume_when_the_log_ends_at_executing_completes():
    """The recorded state is EXECUTING: the resume must move on to the challenge."""
    events, runs = EventStore(), RunStore()
    first = Orchestrator(Settings(), events, runs)
    _crash_on_transition(first, RunStatus.EXECUTING, after=True)
    with pytest.raises(SimulatedCrash):
        first.start(QUESTION, demo_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    assert runs.get_run(run_id)["status"] == RunStatus.EXECUTING.value
    resumed = Orchestrator(Settings(), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED


def test_a_receipt_can_be_signed_asymmetrically():
    """With an Ed25519 key, anyone holding the public key can verify - no shared secret."""
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    def pem(key, private: bool) -> str:
        if private:
            return key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ).decode()
        return key.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode()

    private = Ed25519PrivateKey.generate()
    public_pem = pem(private.public_key(), private=False)
    other_pem = pem(Ed25519PrivateKey.generate().public_key(), private=False)

    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(receipt_key=pem(private, private=True)), events, runs).start(
        QUESTION, demo_dataset(), pace_ms=0
    )
    receipt = outcome.receipt
    assert receipt.signature_algorithm == "ed25519"
    assert all(c.ok for c in verify_receipt(receipt, demo_dataset(), key=public_pem))
    assert any(
        c.name == "signature" and not c.ok
        for c in verify_receipt(receipt, demo_dataset(), key=other_pem)
    )

    bad = receipt.model_copy(deep=True)
    bad.answer.display = "a different number"
    bad = bad.sealed()
    assert any(
        c.name == "signature" and not c.ok
        for c in verify_receipt(bad, demo_dataset(), key=public_pem)
    )


def test_a_question_grouped_by_segment_runs_one_verified_part_per_segment():
    """'by segment' becomes one verified run per segment, and the parts reconcile."""
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    outcomes = orchestrator.start_all(
        "What was net revenue by segment in Q3?", demo_dataset(), pace_ms=0
    )
    assert len(outcomes) == 3
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    per_segment = sum(o.answer.value for o in outcomes if o.answer is not None)

    total = orchestrator.start("What was net revenue in Q3?", demo_dataset(), pace_ms=0)
    assert total.answer is not None
    assert per_segment == pytest.approx(total.answer.value, abs=0.02)
    # Every part's receipt must verify on its own, including question binding.
    for outcome in outcomes:
        assert outcome.receipt is not None
        checks = verify_receipt(outcome.receipt, demo_dataset())
        assert all(c.ok for c in checks), [
            c.line() for c in checks if not c.ok
        ]


def test_resume_refuses_a_dataset_changed_since_the_run_started(tmp_path):
    """A crash-resume must not certify an answer against different underlying data."""
    dataset = demo_dataset(n_orders=50)
    dataset.write_csvs(tmp_path)
    settings = Settings(dataset_path=str(tmp_path))
    events, runs = EventStore(), RunStore()
    first = Orchestrator(settings, events, runs)
    _crash_on_transition(first, RunStatus.DISPUTED)
    with pytest.raises(SimulatedCrash):
        first.start(QUESTION, dataset, pace_ms=0)
    run_id = runs.list_runs()[0]["id"]

    # Tamper with the on-disk dataset while the run is dead.
    orders_csv = tmp_path / "orders.csv"
    lines = orders_csv.read_text().splitlines()
    lines[1] = lines[1].replace("midmarket", "enterprise")
    orders_csv.write_text("\n".join(lines) + "\n")

    resumed = Orchestrator(settings, events, runs).resume(run_id)
    assert resumed.status in {RunStatus.FAILED, RunStatus.ESCALATED}
    assert resumed.answer is None
    failures = [e for e in events.read(run_id) if e.type == "run.failed"]
    assert failures and "dataset" in failures[-1].payload["error"].lower()


def test_a_question_grouped_by_month_runs_one_verified_part_per_month():
    """'by month in 2026' becomes 12 self-contained monthly verified runs."""
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(), events, runs)
    outcomes = orchestrator.start_all(
        "What was net revenue by month in 2026?", demo_dataset(), pace_ms=0
    )
    assert len(outcomes) == 12
    assert all(o.status is RunStatus.COMPLETED for o in outcomes)
    for outcome in outcomes:
        assert outcome.receipt is not None
        checks = verify_receipt(outcome.receipt, demo_dataset())
        assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
    total = orchestrator.start("What was net revenue in 2026?", demo_dataset(), pace_ms=0)
    assert total.answer is not None
    assert sum(o.answer.value for o in outcomes if o.answer) == pytest.approx(
        total.answer.value, abs=0.05
    )


def test_a_resumed_retry_keeps_its_evidence():
    """The resumed retry must carry its artifacts and ruling into the receipt."""
    events, runs = EventStore(), RunStore()
    first = Orchestrator(Settings(), events, runs)
    _crash_on_transition(first, RunStatus.RETRYING)
    with pytest.raises(SimulatedCrash):
        first.start(QUESTION, demo_dataset(), pace_ms=0)

    run_id = runs.list_runs()[0]["id"]
    resumed = Orchestrator(Settings(), events, runs).resume(run_id)
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.receipt is not None
    assert len(resumed.receipt.rejected_steps) == 2
    assert resumed.receipt.rulings
    assert all(c.ok for c in verify_receipt(resumed.receipt, demo_dataset()))


def test_the_receipt_checks_values_not_only_artifact_hashes(finished):
    """A step can carry the right artifact hash and the wrong claimed value."""
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.steps[0].value = bad.steps[0].value + 1
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(c.name == "accepted[0].sql.value" and not c.ok for c in checks)


ADVERSARIAL_FIRST_QUERIES = {
    "gross (no refunds)": (
        "SELECT ROUND(SUM(oi.qty * oi.unit_price), 2) FROM order_items oi "
        "JOIN orders o ON o.order_id = oi.order_id "
        "WHERE o.segment = 'enterprise' AND o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"
    ),
    "all time": (
        "WITH i AS (SELECT order_id, SUM(qty * unit_price) AS items "
        "FROM order_items GROUP BY order_id), "
        "r AS (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) "
        "SELECT ROUND(SUM(i.items) - SUM(COALESCE(r.refunds, 0)), 2) FROM i "
        "JOIN orders o ON o.order_id = i.order_id LEFT JOIN r ON r.order_id = i.order_id"
    ),
    "wrong segment": (
        "WITH i AS (SELECT order_id, SUM(qty * unit_price) AS items "
        "FROM order_items GROUP BY order_id), "
        "r AS (SELECT order_id, SUM(amount) AS refunds FROM refunds GROUP BY order_id) "
        "SELECT ROUND(SUM(i.items) - SUM(COALESCE(r.refunds, 0)), 2) FROM i "
        "JOIN orders o ON o.order_id = i.order_id LEFT JOIN r ON r.order_id = i.order_id "
        "WHERE o.segment = 'smb' AND o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"
    ),
}


def _run_with_a_wrong_first_query(orchestrator, wrong_sql: str):
    from crosscheck.agents.analyst import Proposed
    from crosscheck.models import Proposal

    original = orchestrator._deps
    state = {"done": False}

    def deps(ctx, budget):
        real_deps = original(ctx, budget)
        real = real_deps.analyst.propose

        def propose(sub_question, critique=None, attempt=0, culprit=None):
            if attempt == 0 and not state["done"]:
                state["done"] = True
                result = real_deps.toolbox.run_sql(wrong_sql)
                value = float(result.scalar() or 0.0)
                return Proposed(
                    proposal=Proposal(
                        claim="adversarial", value=value, sql=wrong_sql, reasoning="wrong"
                    ),
                    sql_result=result,
                )
            return real(sub_question, critique, attempt, culprit)

        real_deps.analyst.propose = propose
        return real_deps

    orchestrator._deps = deps  # type: ignore[method-assign]
    return orchestrator.start(QUESTION, demo_dataset(), pace_ms=0)


@pytest.mark.parametrize(
    "wrong_sql", ADVERSARIAL_FIRST_QUERIES.values(), ids=ADVERSARIAL_FIRST_QUERIES
)
def test_an_adversarial_first_query_is_never_accepted(wrong_sql: str):
    """Not just the seeded naive query: any wrong opening query must be caught."""
    from crosscheck.tools.sql import SQLSandbox

    sandbox = SQLSandbox(demo_dataset())
    try:
        wrong_value = float(sandbox.execute(wrong_sql).scalar() or 0.0)
    finally:
        sandbox.close()
    assert abs(wrong_value - 97653.58) > 0.01  # the case is actually adversarial

    orchestrator = Orchestrator(Settings(), EventStore(), RunStore())
    outcome = _run_with_a_wrong_first_query(orchestrator, wrong_sql)
    if outcome.answer is not None:
        assert outcome.answer.value == pytest.approx(97653.58, abs=0.01)


def _planner_for(dataset):
    from crosscheck.agents.planner import Planner
    from crosscheck.budget import Budget
    from crosscheck.tools.registry import Toolbox
    from crosscheck.tools.sql import SQLSandbox

    return Planner(None, Budget(), Toolbox(dataset, SQLSandbox(dataset), Budget()))


def test_a_yearless_quarter_uses_the_only_year_in_the_data():
    from crosscheck.dataset import Dataset

    dataset = Dataset(
        name="one-year",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "smb", "created_at": "2025-03-01"},
            ],
            "order_items": [{"order_id": "O-1", "qty": 1, "unit_price": 10.0}],
            "refunds": [],
        },
    )
    plan = _planner_for(dataset).plan("What was net revenue in Q3?")
    assert plan.sub_questions[0].filters["start"] == "2025-07-01"


def test_a_yearless_quarter_is_refused_when_the_data_spans_years():
    from crosscheck.dataset import Dataset
    from crosscheck.intent import UnsupportedQuestion

    dataset = Dataset(
        name="two-years",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "smb", "created_at": "2025-03-01"},
                {"order_id": "O-2", "segment": "smb", "created_at": "2026-03-01"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-2", "qty": 1, "unit_price": 10.0},
            ],
            "refunds": [],
        },
    )
    with pytest.raises(UnsupportedQuestion):
        _planner_for(dataset).plan("What was net revenue in Q3?")


def test_a_one_cent_gap_does_not_crash_the_run():
    """The verifier and the protocol must use the same tolerance predicate."""
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(Settings(), events, runs).start(
        "What was the average order value for NA customers between 2026-01-15 and 2026-01-22?",
        demo_dataset(),
        pace_ms=0,
    )
    assert outcome.status in {RunStatus.COMPLETED, RunStatus.ESCALATED}


def test_the_receipt_verifier_does_not_certify_null_as_zero():
    """The run path refuses NULL ("no data"); the receipt verifier must too."""
    from crosscheck.models import ReceiptStep, canonical_json, sha256_text
    from crosscheck.receipts import _verify_with, sql_artifact_content
    from crosscheck.tools.sql import SQLSandbox

    sql = "SELECT SUM(amount) FROM refunds WHERE order_id = 'does-not-exist'"
    sandbox = SQLSandbox(demo_dataset())
    try:
        result = sandbox.execute(sql)
        assert result.scalar() is None
        step = ReceiptStep(
            claim="no data",
            method="sql",
            value=0.0,
            artifact_sha256=sha256_text(canonical_json(sql_artifact_content(result.to_dict()))),
            inputs={"sql": sql},
        )
        checks = _verify_with([step], demo_dataset(), sandbox, "accepted")
    finally:
        sandbox.close()
    assert any(not check.ok and "no-data" in check.name for check in checks)


@pytest.mark.parametrize(
    "question",
    ["What was MRR in Q3 2030?", "What was MRR for refunded orders?"],
)
def test_a_period_or_status_filter_on_mrr_is_refused(question: str):
    """MRR is point-in-time; the filter used to be dropped and the answer certified."""
    from crosscheck.dataset import demo_saas_dataset
    from crosscheck.intent import UnsupportedQuestion

    with pytest.raises(UnsupportedQuestion):
        _planner_for(demo_saas_dataset()).plan(question)


def test_a_relabelled_receipt_fails_its_metric_binding(finished):
    """The steps must compute the metric the receipt says it answered."""
    _, outcome, _, _ = finished
    bad = outcome.receipt.model_copy(deep=True)
    bad.metric = "order_count"  # the steps are still revenue
    checks = verify_receipt(bad.sealed(), demo_dataset())
    assert any(c.name == "metric" and not c.ok for c in checks)


def test_a_sql_step_that_reads_no_table_fails(finished):
    """A constant is not the SQL method, in a receipt too."""
    from crosscheck.models import ReceiptStep, canonical_json, sha256_text
    from crosscheck.receipts import _verify_with
    from crosscheck.tools.sql import SQLSandbox

    _, outcome, _, _ = finished
    sql = "SELECT 97653.58 AS net_revenue"
    sandbox = SQLSandbox(demo_dataset())
    try:
        result = sandbox.execute(sql)
        content = dict(result.to_dict())
        content.pop("elapsed_ms", None)
        step = ReceiptStep(
            claim="constant",
            method="sql",
            value=float(result.scalar() or 0.0),
            artifact_sha256=sha256_text(canonical_json(content)),
            inputs={"sql": sql},
        )
        checks = _verify_with([step], demo_dataset(), sandbox, "accepted")
    finally:
        sandbox.close()
    assert any(not c.ok and "uses-dataset" in c.name for c in checks)


def test_cli_verify_rejects_a_receipt_that_is_not_the_runs(tmp_path):
    """A genuine receipt relabelled and resealed is not the run's receipt."""
    from crosscheck.cli import main

    db = str(tmp_path / "cli.db")
    events, runs = EventStore(db), RunStore(db)
    outcome = Orchestrator(Settings(db_path=db), events, runs).start(QUESTION, demo_dataset())
    receipt = outcome.receipt
    path = tmp_path / "receipt.json"
    path.write_text(receipt.model_dump_json())
    assert main(["verify", str(path), "--dataset", "data/demo", "--db", db]) == 0

    relabelled = receipt.model_copy(deep=True)
    relabelled.question = "What is my bank balance?"
    path.write_text(relabelled.sealed().model_dump_json())
    assert main(["verify", str(path), "--dataset", "data/demo", "--db", db]) == 1
