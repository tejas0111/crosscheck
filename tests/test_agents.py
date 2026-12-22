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


def test_agent_gives_up_after_two_invalid_outputs():
    gateway = FakeGateway(["nope", "still nope"])
    with pytest.raises(AgentError):
        make_planner(gateway).plan("q")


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
    assert "503" in seen[-1]["reason"]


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
