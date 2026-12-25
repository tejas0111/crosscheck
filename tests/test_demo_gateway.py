"""Exercise the real HTTP gateway against a scripted simulation, not a real LLM."""

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.demo_gateway import scripted_server
from crosscheck.events import EventStore
from crosscheck.llm.prompts import analyst_system, analyst_user
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore

QUESTION = "What was net revenue in Q3 for enterprise customers?"


def test_loopback_chat_completion_returns_json_in_assistant_message():
    with scripted_server() as server:
        url = urlsplit(server.url)
        assert url.hostname == "127.0.0.1" and url.port and url.path == "/v1"
        response = httpx.post(
            server.url + "/chat/completions",
            json={
                "model": "scripted",
                "messages": [
                    {"role": "system", "content": analyst_system("orders")},
                    {"role": "user", "content": analyst_user(QUESTION, {}, None)},
                ],
            },
        )
    response.raise_for_status()
    body = response.json()
    assert body["model"] == "scripted"
    message = body["choices"][0]["message"]
    assert message["role"] == "assistant"
    assert json.loads(message["content"])["value"] == 999.0


def test_http_dispute_seals_and_replays_second_derivation():
    events, runs = EventStore(), RunStore()
    dataset = demo_dataset()
    with scripted_server() as server:
        settings = Settings(
            model_base_url=server.url, model_api_key="local-scripted", model_name="scripted"
        )
        outcome = Orchestrator(settings, events, runs).start(QUESTION, dataset, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED
    assert outcome.answer and outcome.answer.value == 97653.58
    receipt = runs.get_receipt(outcome.run_id)
    assert receipt and receipt.model_mode == "online"
    kinds = [event.type for event in events.read(outcome.run_id)]
    assert "model.called" in kinds and "model.fallback" not in kinds
    assert kinds.count("claim.corrected") == 1
    assert receipt.model_derivation["agrees_with_recompute"] is True
    checks = verify_receipt(receipt, dataset, events=events)
    assert any(c.name == "model.derivation-reexecuted" for c in checks)
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]


def test_json_demo_labels_simulation_and_reports_verification():
    result = subprocess.run(
        [sys.executable, "scripts/online_demo.py", "--json"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["scripted_simulation"] is True
    assert "not a real LLM" in result.stderr
    assert report["server_url"].startswith("http://127.0.0.1:")
    assert report["model_mode"] == "online"
    assert {"model.called", "claim.corrected"} <= set(report["events"])
    assert report["verified"] is True
    assert report["checks"]["model.derivation-reexecuted"] is True
