"""End-to-end through the online model path, with a scripted gateway.

Proves the LLM code path (prompt -> JSON -> schema validation -> tools -> protocol)
works end to end without needing a network or a key, and that the guardrails hold:
a model-stated number that disagrees with its own artifact is corrected, and a
verifier's number is always the artifact's.
"""

from __future__ import annotations

import json

import pytest

from crosscheck.agents.analyst import naive_revenue_sql, rigorous_revenue_sql
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.llm.base import ModelResponse
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore

FILTERS = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}


class ScriptedGateway:
    """Answers each role in character, like a cooperative but fallible model."""

    name = "scripted"

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, system: str, user: str) -> ModelResponse:
        self.calls += 1
        if "You are the Planner" in system:
            payload = {
                "sub_questions": [
                    {
                        "id": "sq-1",
                        "question": "What was net revenue in Q3 for enterprise customers?",
                        "metric": "revenue",
                        "filters": FILTERS,
                    }
                ],
                "success_criteria": "A second independent method must agree.",
            }
        elif "You are the Analyst" in system:
            retry = "critique" in user.lower()
            payload = {
                "claim": "Net revenue is $999.00",
                # The stated value is deliberately wrong: the protocol must trust the
                # artifact, not the model's arithmetic.
                "value": 999.0,
                "unit": "USD",
                "sql": rigorous_revenue_sql(FILTERS) if retry else naive_revenue_sql(FILTERS),
                "method": "sql",
                "reasoning": "retry" if retry else "first pass",
            }
        elif "You are the Verifier" in system:
            payload = {
                "agrees": True,
                "value": 12345.0,  # also ignored: the artifact value wins
                "method": "recompute",
                "reasoning": "checked independently",
                "detail": {},
            }
        else:
            payload = {
                "culprit": "analyst",
                "critique": "The refunds join duplicates item rows; pre-aggregate per order.",
                "actionable": True,
            }
        return ModelResponse(
            text=json.dumps(payload), model="scripted", prompt_tokens=10, completion_tokens=5
        )


def test_online_model_path_end_to_end():
    events, runs = EventStore(), RunStore()
    settings = Settings(model_base_url="http://scripted.invalid/v1")
    orchestrator = Orchestrator(settings, events, runs)
    gateway = ScriptedGateway()
    orchestrator._gateway = lambda: gateway  # type: ignore[method-assign]

    outcome = orchestrator.start(
        "What was net revenue in Q3 for enterprise customers?", demo_dataset(), pace_ms=0
    )

    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None
    assert outcome.answer.value == pytest.approx(97653.58, abs=0.01)
    assert gateway.calls > 0

    kinds = [e.type for e in events.read(outcome.run_id)]
    assert "model.called" in kinds
    # the "said vs did" guardrail fired because the model stated 999.00
    assert "claim.corrected" in kinds
    corrected = next(e for e in events.read(outcome.run_id) if e.type == "claim.corrected")
    assert corrected.payload["stated"] == 999.0
    # the verifier's challenge value is the artifact's, never the model's 12345
    challenge = next(e for e in events.read(outcome.run_id) if e.type == "challenge.issued")
    assert challenge.payload["value"] == pytest.approx(97653.58, abs=0.01)
    # and the whole thing is still a valid, verifiable record
    assert events.verify_chain(outcome.run_id)


def test_the_analyst_prompt_describes_the_dataset_it_actually_gets():
    """A SaaS dataset must not be described with the warehouse schema."""
    from crosscheck.agents.analyst import Analyst
    from crosscheck.budget import Budget
    from crosscheck.dataset import demo_saas_dataset
    from crosscheck.models import SubQuestion
    from crosscheck.tools.registry import Toolbox
    from crosscheck.tools.sql import SQLSandbox

    class CapturingGateway:
        name = "capturing"
        system = ""

        def complete(self, system: str, user: str) -> ModelResponse:
            self.system = system
            return ModelResponse(
                text=json.dumps(
                    {
                        "claim": "MRR",
                        "value": 1.0,
                        "unit": "USD",
                        "sql": "SELECT COUNT(*) FROM subscriptions",
                        "method": "sql",
                        "reasoning": "x",
                    }
                ),
                model="fake",
                prompt_tokens=1,
                completion_tokens=1,
            )

    gateway = CapturingGateway()
    dataset = demo_saas_dataset()
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    Analyst(gateway, Budget(), toolbox).propose(
        SubQuestion(id="sq-1", question="What is MRR?", metric="mrr")
    )
    assert "subscriptions" in gateway.system and "accounts" in gateway.system
    assert "order_items" not in gateway.system


QUESTION_TEXT = "What was net revenue in Q3 for enterprise customers?"


class FlakyGateway:
    """Fails the calls for one role, then behaves like the scripted model."""

    name = "flaky"

    def __init__(self, failures: dict[str, list]) -> None:
        self.inner = ScriptedGateway()
        self.failures = {role: list(items) for role, items in failures.items()}
        self.calls = 0
        self.prompts: list[str] = []
        self.role_calls: list[str] = []

    def complete(self, system: str, user: str) -> ModelResponse:
        self.calls += 1
        self.prompts.append(user)
        for role, items in self.failures.items():
            if f"You are the {role}" in system:
                self.role_calls.append(role)
            if f"You are the {role}" in system and items:
                failure = items.pop(0)
                if isinstance(failure, Exception):
                    raise failure
                return ModelResponse(
                    text=failure, model="flaky", prompt_tokens=1, completion_tokens=1
                )
        return self.inner.complete(system, user)


def _run(gateway, fallback: str = "policy"):
    events, runs = EventStore(), RunStore()
    settings = Settings(
        model_base_url="http://scripted.invalid/v1", model_fallback=fallback
    )
    orchestrator = Orchestrator(settings, events, runs)
    orchestrator._gateway = lambda: gateway  # type: ignore[method-assign]
    outcome = orchestrator.start(QUESTION_TEXT, demo_dataset(), pace_ms=0)
    return outcome, [e.type for e in events.read(outcome.run_id)]


def test_invalid_json_is_repaired_once():
    gateway = FlakyGateway({"Planner": ["this is not json"]})
    outcome, kinds = _run(gateway)
    assert outcome.status is RunStatus.COMPLETED
    assert kinds.count("model.called") >= 2
    # repaired, not abandoned to the policy
    assert "model.fallback" not in kinds
    # the repair prompt carries the validation error back to the model
    assert "json" in gateway.prompts[1].lower()


def test_two_invalid_outputs_fall_back_to_the_policy():
    gateway = FlakyGateway({"Planner": ["not json", "still not json", "also not json"]})
    outcome, kinds = _run(gateway)
    assert outcome.status is RunStatus.COMPLETED
    assert "model.fallback" in kinds


def test_two_hallucinated_queries_fall_back_to_the_policy():
    """One bad query is repaired (see above); a second one is a fallback."""
    bad_sql = json.dumps(
        {
            "claim": "x",
            "value": 1.0,
            "unit": "USD",
            "sql": "SELECT * FROM orders WHERE does_not_exist = 1",
            "method": "sql",
            "reasoning": "x",
        }
    )
    gateway = FlakyGateway({"Analyst": [bad_sql, bad_sql]})
    outcome, kinds = _run(gateway)
    assert outcome.status is RunStatus.COMPLETED
    assert "model.fallback" in kinds


def test_a_gateway_timeout_falls_back_to_the_policy():
    from crosscheck.llm.base import ModelError

    gateway = FlakyGateway({"Planner": [ModelError("upstream timeout")] * 5})
    outcome, kinds = _run(gateway)
    assert outcome.status is RunStatus.COMPLETED
    assert "model.fallback" in kinds


def test_without_fallback_a_model_failure_fails_the_run():
    from crosscheck.llm.base import ModelError

    events, runs = EventStore(), RunStore()
    settings = Settings(model_base_url="http://scripted.invalid/v1", model_fallback="none")
    orchestrator = Orchestrator(settings, events, runs)
    orchestrator._gateway = lambda: FlakyGateway(  # type: ignore[method-assign]
        {"Planner": [ModelError("upstream timeout")] * 5}
    )
    with pytest.raises(ModelError):
        orchestrator.start(QUESTION_TEXT, demo_dataset(), pace_ms=0)
    run_id = runs.list_runs()[0]["id"]
    assert runs.get_run(run_id)["status"] == "FAILED"


def test_a_model_sql_error_is_repaired_once():
    """The database's error goes back to the model instead of straight to fallback."""
    bad_sql = json.dumps(
        {
            "claim": "x",
            "value": 1.0,
            "unit": "USD",
            "sql": "SELECT * FROM orders WHERE does_not_exist = 1",
            "method": "sql",
            "reasoning": "x",
        }
    )
    gateway = FlakyGateway({"Analyst": [bad_sql]})
    outcome, kinds = _run(gateway)
    assert outcome.status is RunStatus.COMPLETED
    assert "model.fallback" not in kinds
    # the repair prompt carries the database's error
    assert any("no such column" in prompt for prompt in gateway.prompts)


def test_online_verifier_executes_a_model_proposed_independent_derivation():
    """In online mode the model can propose a runnable second derivation."""
    from crosscheck.receipts import verify_receipt

    derivation = rigorous_revenue_sql(FILTERS)
    base = ScriptedGateway()
    original_complete = base.complete

    def with_derivation(system: str, user: str):
        response = original_complete(system, user)
        if "You are the Verifier" in system:
            body = json.loads(response.text)
            body["model_derivation"] = {"sql": derivation}
            return ModelResponse(text=json.dumps(body), model=response.model)
        return response

    base.complete = with_derivation  # type: ignore[method-assign]
    events, runs = EventStore(), RunStore()
    orchestrator = Orchestrator(Settings(model_base_url="http://scripted.invalid/v1"), events, runs)
    gateway = base
    orchestrator._gateway = lambda: gateway  # type: ignore[method-assign]
    question = "What was net revenue in Q3 for enterprise customers?"
    outcome = orchestrator.start(question, demo_dataset(), pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    checks = verify_receipt(receipt, demo_dataset(), events=events)
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
    assert receipt.model_derivation["agrees_with_recompute"] is True
    assert receipt.model_derivation["value"] == pytest.approx(97653.58, abs=0.01)
    assert any(c.name == "model.derivation-reexecuted" and c.ok for c in checks)
    assert gateway.calls > 0


def test_verifier_user_contains_json_schema_instruction():
    """verifier_user must append the strict JSON schema for Challenge, so the model
    returns valid JSON instead of prose, avoiding the fallback loop."""
    from crosscheck.llm.prompts import verifier_user
    from crosscheck.models import Proposal

    result = verifier_user(
        "What was net revenue in Q3 for enterprise customers?",
        Proposal(claim="test", value=100.0, unit="USD", sql="SELECT 1"),
        {"revenue": 99.0, "detail": {}},
    )
    assert "Challenge" in result, (
        "verifier_user output must contain 'Challenge' schema reference"
    )
    assert "reasoning" in result, (
        "verifier_user output must contain 'reasoning' schema field"
    )
    # Also verify the _schema output is present (contains the full JSON schema)
    assert '"Challenge"' in result or '"reasoning"' in result


def test_a_constant_sql_is_not_accepted_as_a_method():
    """A query that reads no table cannot be the analyst's method, even if it matches."""
    constant = json.dumps(
        {
            "claim": "x",
            "value": 97653.58,
            "unit": "USD",
            "sql": "SELECT 97653.58 AS net_revenue",
            "method": "sql",
            "reasoning": "x",
        }
    )
    gateway = FlakyGateway({"Analyst": [constant]})
    outcome, kinds = _run(gateway)
    assert outcome.status is RunStatus.COMPLETED
    # it was sent back for repair, not accepted on the first try
    assert gateway.role_calls.count("Analyst") >= 2
    assert "model.fallback" not in kinds
