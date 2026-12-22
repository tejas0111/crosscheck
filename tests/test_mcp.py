"""The MCP server: JSON-RPC framing, tool discovery, and real tool calls."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from crosscheck.config import Settings
from crosscheck.mcp import MCPServer


@pytest.fixture()
def server(tmp_path):
    settings = Settings(
        db_path=str(tmp_path / "mcp.db"),
        data_dir=str(tmp_path / "var"),
        dataset_path="data/demo",
    )
    return MCPServer(settings)


def call(server: MCPServer, name: str, arguments: dict, msg_id: int = 1) -> dict:
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": msg_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert response is not None
    return response["result"]


def test_initialize_and_notifications(server):
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "capabilities": {}},
        }
    )
    assert response["result"]["serverInfo"]["name"] == "crosscheck"
    assert response["result"]["capabilities"]["tools"] == {"listChanged": False}
    # notifications get no response
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_tools_are_discoverable(server):
    response = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {tool["name"] for tool in response["result"]["tools"]}
    assert names == {"ask_data", "verify_receipt", "list_datasets"}
    for tool in response["result"]["tools"]:
        assert tool["inputSchema"]["type"] == "object"


def test_unknown_method_is_an_error(server):
    response = server.handle({"jsonrpc": "2.0", "id": 3, "method": "nope"})
    assert response["error"]["code"] == -32601


def test_ask_data_returns_a_verified_answer(server):
    result = call(
        server,
        "ask_data",
        {"question": "What was net revenue in Q3 for enterprise customers?"},
    )
    assert result["isError"] is False
    payload = json.loads(result["content"][0]["text"])
    assert payload["status"] == "COMPLETED"
    assert payload["answer"]["display"] == "$97,653.58"
    assert payload["receipt_hash"]
    assert [v["kind"] for v in payload["verdicts"]] == ["DISPUTED", "ACCEPTED"]


def test_verify_receipt_tool(server):
    result = call(
        server,
        "ask_data",
        {"question": "How many orders were there in Q3 for enterprise customers?"},
    )
    run_id = json.loads(result["content"][0]["text"])["run_id"]
    receipt = server.runs.get_receipt(run_id).model_dump()
    verified = call(server, "verify_receipt", {"receipt": receipt})
    payload = json.loads(verified["content"][0]["text"])
    assert payload["ok"] is True
    assert any(check["name"].startswith("rejected[") for check in payload["checks"])


def test_bad_arguments_are_tool_errors_not_crashes(server):
    result = call(server, "ask_data", {"question": "hi"})
    assert result["isError"] is True
    assert "8 characters" in result["content"][0]["text"]
    unknown = call(server, "ask_data", {"question": "a real question here", "dataset": "nope"})
    assert unknown["isError"] is True


def test_stdio_transport(tmp_path):
    """The real wire: newline-delimited JSON-RPC over stdin/stdout."""
    root = os.getcwd()
    env = dict(
        os.environ,
        CROSSCHECK_DB=str(tmp_path / "stdio.db"),
        CROSSCHECK_DATA_DIR=str(tmp_path / "var"),
        CROSSCHECK_DATASET="data/demo",
        PYTHONPATH=f"{root}/src",
    )
    messages = "\n".join(
        [
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2024-11-05", "capabilities": {}},
                }
            ),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            "this is not json",
        ]
    )
    process = subprocess.run(
        [sys.executable, "-m", "crosscheck.cli", "mcp"],
        input=messages + "\n",
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
        timeout=60,
    )
    lines = [json.loads(line) for line in process.stdout.splitlines() if line.strip()]
    assert [m["id"] for m in lines] == [1, 2, None]
    assert lines[1]["result"]["tools"]
    assert lines[2]["error"]["code"] == -32700  # a bad line does not kill the server
