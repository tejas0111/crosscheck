"""Agent contracts: strict JSON, one repair attempt, hard budget."""

from __future__ import annotations

import pytest

from crosscheck.agents.base import AgentError, extract_json
from crosscheck.agents.planner import Planner
from crosscheck.budget import Budget, BudgetExceeded
from crosscheck.dataset import demo_dataset
from crosscheck.llm.base import ModelError, ModelResponse
from crosscheck.tools.registry import Toolbox
from crosscheck.tools.sql import SQLSandbox


class FakeGateway:
    name = "fake"

    def __init__(self, replies: list[str]) -> None:
        self.replies = replies
        self.calls = 0
        self.last_user = ""

    def complete(self, system: str, user: str) -> ModelResponse:
        self.last_user = user
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        return ModelResponse(text=reply, model="fake", prompt_tokens=10, completion_tokens=5)


def make_planner(gateway, budget: Budget | None = None) -> Planner:
    dataset = demo_dataset()
    budget = budget or Budget()
    toolbox = Toolbox(dataset, SQLSandbox(dataset), budget)
    return Planner(gateway, budget, toolbox)


def test_extract_json_from_noise():
    assert extract_json('sure, here: {"a": {"b": 1}} hope that helps') == '{"a": {"b": 1}}'
    assert extract_json('{"s": "brace } inside"}') == '{"s": "brace } inside"}'


def test_extract_json_rejects_non_json():
    with pytest.raises(AgentError):
        extract_json("no json here")
    with pytest.raises(AgentError):
        extract_json('{"unterminated": 1')


def test_agent_repairs_invalid_output_once():
    good = (
        '{"sub_questions": [{"id": "sq-1", "question": "q", "metric": "revenue"}], '
        '"success_criteria": "both methods agree"}'
    )
    gateway = FakeGateway(["not json at all", good])
    planner = make_planner(gateway)
    plan = planner.plan("what was revenue?")
    assert plan.sub_questions[0].id == "sq-1"
    assert gateway.calls == 2
    assert "invalid" in gateway.last_user.lower()


def test_agent_gives_up_after_three_invalid_outputs():
    """Agent gives up after max_retries (3) invalid model outputs, raising ModelError."""
    gateway = FakeGateway(["nope", "still nope", "still nope"])
    with pytest.raises(ModelError) as exc_info:
        make_planner(gateway).plan("q")
    assert "3 attempts" in str(exc_info.value)


def test_budget_blocks_before_the_call():
    gateway = FakeGateway(['{"sub_questions": [], "success_criteria": "x"}'])
    budget = Budget(max_model_calls=0)
    with pytest.raises(BudgetExceeded):
        make_planner(gateway, budget).plan("q")
    assert gateway.calls == 0


class FailingGateway:
    name = "failing"

    def complete(self, system: str, user: str) -> ModelResponse:
        raise ModelError("upstream 503")


def test_agent_falls_back_to_policy_and_says_so():
    seen: list[dict] = []
    dataset = demo_dataset()
    planner = Planner(
        FailingGateway(),
        Budget(),
        Toolbox(dataset, SQLSandbox(dataset), Budget()),
        audit=seen.append,
        fallback=True,
    )
    plan = planner.plan("What was net revenue in Q3 for enterprise customers?")
    assert plan.sub_questions[0].filters["segment"] == "enterprise"
    assert seen and seen[-1]["event"] == "fallback"
    # After 3 retries exhausted, ModelError is raised and _can_fallback routes to offline policy
    assert seen and "ModelError" in str(seen[-1]["reason"])


def test_agent_without_fallback_raises_on_model_failure():
    dataset = demo_dataset()
    planner = Planner(
        FailingGateway(), Budget(), Toolbox(dataset, SQLSandbox(dataset), Budget())
    )
    with pytest.raises(ModelError):
        planner.plan("What was net revenue in Q3 for enterprise customers?")


def test_offline_planner_is_a_real_policy():
    planner = Planner(None, Budget(), Toolbox(demo_dataset(), SQLSandbox(demo_dataset()), Budget()))
    plan = planner.plan("What was net revenue in Q3 for enterprise customers?")
    filters = plan.sub_questions[0].filters
    assert filters == {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    assert "independent" in plan.success_criteria


def test_offline_analyst_retry_is_driven_by_the_critique():
    """A retry that ignores the ruling is a script, not a correction."""
    from crosscheck.agents.analyst import Analyst
    from crosscheck.models import SubQuestion

    analyst = Analyst(None, Budget(), Toolbox(demo_dataset(), SQLSandbox(demo_dataset()), Budget()))
    sub = SubQuestion(id="sq-1", question="What was revenue?", metric="revenue")

    unrelated = analyst.propose(
        sub, critique="The verifier's total does not match its evidence.", attempt=1
    )
    targeted = analyst.propose(
        sub,
        critique="The join duplicates every item row for each refund. Pre-aggregate per order.",
        attempt=1,
    )
    assert unrelated.proposal.sql == analyst.propose(sub, attempt=0).proposal.sql
    assert targeted.proposal.sql != unrelated.proposal.sql
    assert "ruling" in targeted.proposal.reasoning.lower()
    # Even without a matching keyword, a ruling that blames the analyst's number
    # must make the retry re-derive instead of repeating the query.
    blamed = analyst.propose(
        sub, critique="Your total does not reconcile with the evidence.", attempt=1,
        culprit="analyst",
    )
    assert blamed.proposal.sql == targeted.proposal.sql
    cleared = analyst.propose(
        sub, critique="Your total does not reconcile with the evidence.", attempt=1,
        culprit="verifier",
    )
    assert cleared.proposal.sql == unrelated.proposal.sql


def test_a_model_ruling_is_grounded_in_the_artifacts():
    """A model may explain, but the artifacts decide who is at fault."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.llm.base import ModelResponse
    from crosscheck.models import Challenge, Proposal, SubQuestion
    from crosscheck.tools.recompute import recompute_metric
    from crosscheck.tools.sql import SQLResult

    class ContrarianGateway:
        name = "contrarian"

        def complete(self, system: str, user: str) -> ModelResponse:
            return ModelResponse(
                text='{"culprit": "verifier", "critique": "the verifier must be wrong",'
                ' "actionable": true}',
                model="fake",
                prompt_tokens=1,
                completion_tokens=1,
            )

    dataset = demo_dataset()
    evidence = recompute_metric(dataset, metric="revenue")
    proposal = Proposal(
        claim="Net revenue",
        value=float(evidence["naive_join_value"]),
        sql="SELECT 1",
        reasoning="naive join",
    )
    challenge = Challenge(agrees=False, value=float(evidence["value"]), detail=evidence)
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    adjudicator = Adjudicator(ContrarianGateway(), Budget(), toolbox)
    ruling = adjudicator.adjudicate(
        SubQuestion(id="sq-1", question="What was revenue?", metric="revenue"),
        proposal,
        SQLResult(sql="SELECT 1", columns=["n"], rows=[[1]]),
        challenge,
    )
    assert ruling.culprit == "analyst"
    assert "grounded" in ruling.critique.lower()


def test_the_adjudicator_blames_the_analyst_without_a_multi_refund_order():
    """One refund row still inflates the refund sum; the ruling must not need 2+."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.dataset import Dataset
    from crosscheck.models import Challenge, Proposal, SubQuestion
    from crosscheck.tools.recompute import recompute_metric

    dataset = Dataset(
        name="single-refund",
        tables={
            "orders": [{"order_id": "O-1", "segment": "smb", "created_at": "2026-01-01"}],
            "order_items": [
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
            ],
            "refunds": [{"order_id": "O-1", "amount": 3.0}],
        },
    )
    evidence = recompute_metric(dataset, metric="revenue")
    assert evidence["orders_with_multiple_refunds"] == 0
    proposal = Proposal(
        claim="naive", value=float(evidence["naive_join_value"]), sql="SELECT 1"
    )
    challenge = Challenge(agrees=False, value=float(evidence["value"]), detail=evidence)
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    sub = SubQuestion(id="sq-1", question="What was net revenue?", metric="revenue")
    ruling = Adjudicator(None, Budget(), toolbox)._rule(proposal, challenge, sub)
    assert ruling.culprit == "analyst"
    assert ruling.actionable


def test_the_adjudicator_recomputes_instead_of_trusting_the_verifier_facts():
    """The adjudicator of a dispute must not decide from one disputant's payload."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.agents.analyst import naive_revenue_sql
    from crosscheck.models import Challenge, Proposal, SubQuestion
    from crosscheck.tools.recompute import recompute_metric
    from crosscheck.tools.sql import SQLSandbox

    dataset = demo_dataset()
    filters = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    sub = SubQuestion(
        id="sq-1", question="What was net revenue?", metric="revenue", filters=filters
    )
    evidence = recompute_metric(dataset, metric="revenue", **filters)
    sandbox = SQLSandbox(dataset)
    try:
        naive = sandbox.execute(naive_revenue_sql(filters))
    finally:
        sandbox.close()
    proposal = Proposal(
        claim="naive", value=float(naive.scalar() or 0.0), sql=naive_revenue_sql(filters)
    )
    # The verifier's payload is lying: it hides the inflation and denies its own value.
    lying = dict(evidence, naive_join_value=proposal.value, value=0.0)
    challenge = Challenge(agrees=False, value=float(evidence["value"]), detail=lying)
    adjudicator = Adjudicator(None, Budget(), Toolbox(dataset, SQLSandbox(dataset), Budget()))
    ruling = adjudicator._rule(proposal, challenge, sub)
    assert ruling.culprit == "analyst"


@pytest.mark.parametrize("metric", ["revenue", "order_count", "aov"])
def test_the_adjudicators_naive_value_matches_the_ordinary_query(metric: str):
    """Its own Python computation must agree with the query it replaces."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.agents.analyst import naive_sql
    from crosscheck.tools.sql import SQLSandbox

    dataset = demo_dataset()
    filters = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    sandbox = SQLSandbox(dataset)
    try:
        expected = float(sandbox.execute(naive_sql(metric, filters)).scalar() or 0.0)
    finally:
        sandbox.close()
    assert Adjudicator._naive_join_value(dataset, metric, filters) == pytest.approx(
        expected, abs=0.01
    )


def test_the_adjudicators_naive_mrr_matches_the_ordinary_query():
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.agents.analyst import naive_mrr_sql
    from crosscheck.dataset import demo_saas_dataset
    from crosscheck.tools.sql import SQLSandbox

    dataset = demo_saas_dataset()
    filters = {"segment": "enterprise"}
    sandbox = SQLSandbox(dataset)
    try:
        expected = float(sandbox.execute(naive_mrr_sql(filters)).scalar() or 0.0)
    finally:
        sandbox.close()
    assert Adjudicator._naive_join_value(dataset, "mrr", filters) == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("metric", ["revenue", "order_count", "aov"])
def test_the_adjudicators_row_level_value_matches_the_recompute(metric: str):
    """Its own SQL computation must agree with the method it no longer calls."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.tools.recompute import recompute_metric

    dataset = demo_dataset()
    filters = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    expected = recompute_metric(dataset, metric=metric, **filters)["value"]
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    adjudicator = Adjudicator(None, Budget(), toolbox)
    assert adjudicator._row_level_value(dataset, metric, filters) == pytest.approx(
        expected, abs=0.01
    )


def test_the_adjudicators_row_level_value_matches_for_mrr():
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.dataset import demo_saas_dataset
    from crosscheck.tools.recompute import recompute_metric

    dataset = demo_saas_dataset()
    filters = {"segment": "enterprise"}
    expected = recompute_metric(dataset, metric="mrr", **filters)["value"]
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    adjudicator = Adjudicator(None, Budget(), toolbox)
    assert adjudicator._row_level_value(dataset, "mrr", filters) == pytest.approx(
        expected, abs=0.01
    )


def test_the_adjudicator_admits_when_it_cannot_recompute_a_metric():
    """A declared metric has no built-in row-level SQL: say so, never use revenue's."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.models import SubQuestion

    dataset = demo_dataset()
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    adjudicator = Adjudicator(None, Budget(), toolbox)
    sub = SubQuestion(id="sq-1", question="How many units?", metric="units")
    assert adjudicator._own_numbers(sub) == (None, None)
    with pytest.raises(ValueError):
        adjudicator._row_level_value(dataset, "units", {})


def test_each_budget_limit_stops_work():
    from crosscheck.budget import Budget, BudgetExceeded

    with pytest.raises(BudgetExceeded, match="model call"):
        Budget(max_model_calls=0).spend_model()
    with pytest.raises(BudgetExceeded, match="tool call"):
        Budget(max_tool_calls=0).spend_tool()
    with pytest.raises(BudgetExceeded, match="token"):
        Budget(max_tokens=10).record_tokens(11)
    with pytest.raises(BudgetExceeded, match="wall-clock"):
        Budget(max_wall_seconds=-1).spend_tool()


def test_the_projection_understands_every_recorded_fact():
    from crosscheck.events import EventStore
    from crosscheck.models import RunStatus
    from crosscheck.protocol import RunFacts

    store = EventStore()
    store.append("run_1", "run.status", "protocol", {"status": "ADJUDICATING"})
    store.append("run_1", "run.status", "protocol", {"status": "not-a-state"})
    store.append("run_1", "budget.exhausted", "protocol", {"reason": "time"})
    store.append("run_1", "adjudication.ruled", "adjudicator", {"actionable": False})
    store.append("run_1", "run.completed", "system", {})
    facts = RunFacts.from_events(store.read("run_1"), max_retries=2)
    assert facts.history == [RunStatus.ADJUDICATING]  # the bad value is skipped
    assert facts.budget_exhausted is True
    assert facts.no_actionable_ruling is True
    assert facts.answer_published is True


def test_the_adjudicator_applies_the_region_filter():
    """A region-filtered dispute must still reach a culprit, not 'no evidence'."""
    from crosscheck.agents.adjudicator import Adjudicator
    from crosscheck.dataset import Dataset
    from crosscheck.models import Challenge, Proposal, SubQuestion
    from crosscheck.tools.recompute import recompute_metric

    dataset = Dataset(
        name="regions",
        tables={
            "orders": [
                {"order_id": "O-1", "segment": "smb", "region": "EMEA",
                 "created_at": "2026-01-01"},
                {"order_id": "O-2", "segment": "smb", "region": "NA",
                 "created_at": "2026-01-02"},
            ],
            "order_items": [
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-1", "qty": 1, "unit_price": 10.0},
                {"order_id": "O-2", "qty": 1, "unit_price": 100.0},
            ],
            "refunds": [{"order_id": "O-1", "amount": 3.0}],
        },
    )
    filters = {"region": "EMEA"}
    evidence = recompute_metric(dataset, metric="revenue", **filters)
    assert evidence["value"] == 17.0
    proposal = Proposal(
        claim="naive", value=float(evidence["naive_join_value"]), sql="SELECT 1"
    )
    challenge = Challenge(agrees=False, value=float(evidence["value"]), detail=evidence)
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    sub = SubQuestion(
        id="sq-1", question="What was net revenue in EMEA?", metric="revenue",
        filters=filters,
    )
    adjudicator = Adjudicator(None, Budget(), toolbox)
    # its own naive computation must honour the same filter as the query
    assert adjudicator._naive_join_value(dataset, "revenue", filters) == pytest.approx(
        evidence["naive_join_value"]
    )
    ruling = adjudicator._rule(proposal, challenge, sub)
    assert ruling.culprit == "analyst"
    assert ruling.actionable
