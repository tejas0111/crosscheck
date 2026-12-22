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
