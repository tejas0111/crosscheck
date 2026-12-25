import json

import pytest

from crosscheck.config import Settings
from crosscheck.mcp import MCPServer

COMPARISON = "How much did net revenue change from Q2 to Q3 for enterprise customers?"
RANKING = "Which segment had the highest net revenue in Q3?"


@pytest.fixture
def server(tmp_path):
    return MCPServer(Settings(
        db_path=str(tmp_path / "mcp.db"), data_dir=str(tmp_path / "var"), dataset_path="data/demo"
    ))


def ask(server, question):
    response = server._call_tool(1, {"name": "ask_data", "arguments": {"question": question}})
    result = response["result"]
    assert not result["isError"], result
    return json.loads(result["content"][0]["text"])


def accepted_parts(payload, count):
    assert payload["status"] == "COMPLETED"
    parts = payload["parts"]
    assert len(parts) == count
    assert {key: payload[key] for key in parts[0]} == parts[0]
    for part in parts:
        assert part["status"] == "COMPLETED"
        assert part["answer"] and part["receipt_hash"]
        assert part["verdicts"][-1]["kind"] == "ACCEPTED"
    return parts


def test_comparison_links_both_receipts(server):
    payload = ask(server, COMPARISON)
    parts = accepted_parts(payload, 2)
    comparison = payload["comparison"]
    assert comparison["labels"] == ["Q2 2026", "Q3 2026"]
    assert comparison["values"] == pytest.approx([51367.48, 97653.58])
    assert comparison["delta"] == pytest.approx(46286.10)
    assert [p["receipt_hash"] for p in comparison["parts"]] == [p["receipt_hash"] for p in parts]
    assert payload["ranking"] is None


def test_ranking_covers_all_segments(server):
    payload = ask(server, RANKING)
    parts = accepted_parts(payload, 3)
    ranking = payload["ranking"]
    assert ranking["dimension"] == "segment"
    assert ranking["direction"] == "highest"
    rows = ranking["ranking"]
    assert [row["value"] for row in rows] == sorted(
        (part["answer"]["value"] for part in parts), reverse=True
    )
    assert {row["run_id"] for row in rows} == {part["run_id"] for part in parts}
    assert payload["comparison"] is None


def test_single_answer_keeps_first_run_fields(server):
    payload = ask(server, "What was net revenue in Q3 for enterprise customers?")
    accepted_parts(payload, 1)
    assert payload["answer"]["display"] == "$97,653.58"
    assert payload["receipt_hash"]
    assert payload["ranking"] is payload["comparison"] is None


def test_refused_comparison(server):
    payload = ask(server, "Compare net revenue in Q2 and Q3 for a made-up segment")
    assert payload["status"] == "ESCALATED"
    assert payload["answer"] is payload["comparison"] is None
    assert len(payload["parts"]) == 1


def test_missing_comparison_event_withholds_first_answer(server, monkeypatch):
    monkeypatch.setattr(server.orchestrator, "_emit_comparison", lambda *args: None)
    payload = ask(server, COMPARISON)
    assert payload["status"] == "ESCALATED"
    assert payload["answer"] is payload["comparison"] is None
    assert payload["parts"][0]["answer"]


def test_incomplete_ranking_preserves_only_individual_answers(server, monkeypatch):
    def refuse(sub_question, dataset, **kwargs):
        return server.orchestrator.start(
            "What was revenue for a made-up segment?", dataset, run_id=kwargs["run_id"]
        )

    monkeypatch.setattr(server.orchestrator, "start_part", refuse)
    payload = ask(server, RANKING)
    assert payload["status"] == "ESCALATED"
    assert payload["answer"] is payload["ranking"] is None
    assert payload["parts"][0]["answer"]
    assert payload["parts"][1]["answer"] is None
