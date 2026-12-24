"""An online model failure must fail closed by default, not mint a canned receipt."""

from __future__ import annotations

import pytest

from crosscheck import orchestrator
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.llm.base import ModelError
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore


def test_online_model_failure_fails_closed_by_default(monkeypatch):
    assert Settings().model_fallback == "none"

    class DeadGateway:
        name = "dead"

        def __init__(self, *args, **kwargs):
            pass

        def complete(self, system, user):
            raise ModelError("upstream down")

    monkeypatch.setattr(orchestrator, "OpenAICompatGateway", lambda *a, **kw: DeadGateway())
    settings = Settings(model_base_url="http://dead.invalid/v1")
    events, runs = EventStore(), RunStore()
    with pytest.raises(ModelError):
        Orchestrator(settings, events, runs).start(
            "What was net revenue in Q3 for enterprise customers?",
            demo_dataset(),
            pace_ms=0,
        )
    assert runs.list_runs()[0]["status"] == "FAILED"


def test_explicit_policy_opt_in_still_allows_offline_fallback():
    assert Settings(model_fallback="policy").model_fallback == "policy"
