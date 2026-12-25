"""The online path works over a real HTTP OpenAI-compatible endpoint, not just a stub."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from crosscheck.agents.analyst import naive_revenue_sql, rigorous_revenue_sql
from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore

QUESTION = "What was net revenue in Q3 for enterprise customers?"
FILTERS = {
    "segment": "enterprise",
    "start": "2026-07-01",
    "end": "2026-09-30",
}


def _payload(system: str, user: str) -> dict:
    if "You are the Planner" in system:
        return {
            "sub_questions": [
                {"id": "sq-1", "question": QUESTION, "metric": "revenue", "filters": FILTERS}
            ],
            "success_criteria": "A second independent method must agree.",
        }
    if "You are the Analyst" in system:
        retry = "critique" in user.lower()
        return {
            "claim": "Net revenue is $999.00",
            "value": 999.0,  # deliberately wrong claim; artifact value must win
            "unit": "USD",
            "sql": rigorous_revenue_sql(FILTERS) if retry else naive_revenue_sql(FILTERS),
            "method": "sql",
            "reasoning": "retry" if retry else "first pass",
        }
    if "You are the Verifier" in system:
        return {
            "agrees": True,
            "value": 12345.0,
            "method": "recompute",
            "reasoning": "checked independently",
            "detail": {},
        }
    return {
        "culprit": "analyst",
        "critique": "The refunds join duplicates item rows; pre-aggregate per order.",
        "actionable": True,
    }


class _Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_args) -> None:
        pass

    def do_POST(self) -> None:
        if (
            self.path != "/v1/chat/completions"
            or self.headers.get("Authorization") != "Bearer test-key"
        ):
            self.send_response(403)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length))
        system = body["messages"][0]["content"]
        user = body["messages"][1]["content"]
        content = json.dumps(_payload(system, user))
        out = json.dumps(
            {
                "model": body.get("model", "fixture-model"),
                "choices": [{"message": {"role": "assistant", "content": content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


@pytest.fixture(scope="module")
def fixture_endpoint():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Fixture)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()
    server.server_close()


def test_online_protocol_over_real_http_completes_and_seals_online_provenance(fixture_endpoint):
    from crosscheck.dataset import demo_dataset
    from crosscheck.receipts import verify_receipt

    dataset = demo_dataset()
    events, runs = EventStore(), RunStore()
    settings = Settings(
        model_base_url=fixture_endpoint,
        model_api_key="test-key",
        model_name="fixture-model",
        model_fallback="none",
    )
    outcome = Orchestrator(settings, events, runs).start(QUESTION, dataset, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer is not None and outcome.answer.value == pytest.approx(97653.58, abs=0.01)
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt is not None
    assert receipt.model_mode == "online"
    assert all(c.ok for c in verify_receipt(receipt, dataset, events=events))


def test_http_403_fails_closed_with_no_receipt(fixture_endpoint):
    from crosscheck.dataset import demo_dataset

    events, runs = EventStore(), RunStore()
    settings = Settings(
        model_base_url=fixture_endpoint,
        model_api_key="wrong-key",
        model_name="fixture-model",
        model_fallback="none",
    )
    from crosscheck.llm.base import ModelError

    with pytest.raises(ModelError):
        Orchestrator(settings, events, runs).start(QUESTION, demo_dataset(), pace_ms=0)
    assert runs.list_runs()[0]["status"] == RunStatus.FAILED
