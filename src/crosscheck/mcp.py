"""An MCP server so other agents can use Crosscheck as a verification tool.

Transport: stdio, one JSON-RPC 2.0 message per line (the MCP stdio convention).
Tools:
  - ask_data(question, dataset?)  -> runs the protocol, returns a verified answer or an escalation
  - verify_receipt(receipt)       -> re-executes a sealed receipt
  - list_datasets()              -> the registry

The point is composition: an agent that can call `ask_data` can stop guessing numbers.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from .agents.planner import is_comparison_question
from .config import Settings
from .events import EventStore
from .models import Receipt
from .orchestrator import Orchestrator
from .receipts import verify_receipt
from .store import RunStore
from .warehouse import DatasetError, Warehouse

DEFAULT_PROTOCOL = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "ask_data",
        "description": (
            "Ask a question about a tabular dataset. Runs the Crosscheck verification "
            "protocol: an analyst proposes a number with SQL evidence, an independent "
            "method re-derives it, and a disagreement is adjudicated. Returns a verified "
            "answer and receipt hash per part. For rankings and period comparisons, "
            "use ranking or comparison; answer describes only the first part."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "A question about the data."},
                "dataset": {
                    "type": "string",
                    "description": "Dataset name from list_datasets (default: demo).",
                    "default": "demo",
                },
            },
            "required": ["question"],
        },
    },
    {
        "name": "verify_receipt",
        "description": (
            "Re-run a sealed Crosscheck receipt against its dataset. Returns every check "
            "(seal, dataset hash, each method's value and artifact hash, the rejected "
            "attempt, and the final answer)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "receipt": {"type": "object", "description": "The receipt JSON."}
            },
            "required": ["receipt"],
        },
    },
    {
        "name": "list_datasets",
        "description": "List the datasets available to ask_data.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class MCPServer:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.events = EventStore(self.settings.workspace_db_path)
        self.runs = RunStore(self.settings.workspace_db_path)
        seed = Path(self.settings.dataset_path)
        self.warehouse = Warehouse(
            seed,
            self.settings.workspace_data_dir / "datasets",
            seed_name=seed.stem if seed.is_file() else "demo",
        )
        self.orchestrator = Orchestrator(
            self.settings, self.events, self.runs, warehouse=self.warehouse
        )

    # -- protocol --------------------------------------------------------------
    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Handle one JSON-RPC message. Returns None for notifications."""
        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params") or {}

        if msg_id is None:  # notification: initialized, cancelled, ...
            return None

        if method == "initialize":
            requested = params.get("protocolVersion")
            return _result(
                msg_id,
                {
                    "protocolVersion": requested or DEFAULT_PROTOCOL,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "crosscheck", "version": "0.1.0"},
                },
            )
        if method == "ping":
            return _result(msg_id, {})
        if method == "tools/list":
            return _result(msg_id, {"tools": TOOLS})
        if method == "tools/call":
            return self._call_tool(msg_id, params)
        return _error(msg_id, -32601, f"method not found: {method}")

    def _call_tool(self, msg_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        arguments = params.get("arguments") or {}
        payload: Any
        try:
            if name == "ask_data":
                payload = self._ask_data(arguments)
            elif name == "verify_receipt":
                payload = self._verify_receipt(arguments)
            elif name == "list_datasets":
                payload = [info.to_dict() for info in self.warehouse.list()]
            else:
                return _result(
                    msg_id,
                    _content(f"unknown tool {name!r}", is_error=True),
                )
        except (DatasetError, KeyError, ValueError) as exc:
            return _result(msg_id, _content(f"{type(exc).__name__}: {exc}", is_error=True))
        return _result(msg_id, _content(json.dumps(payload, indent=2, default=str)))

    def _ask_data(self, arguments: dict[str, Any]) -> dict[str, Any]:
        question = str(arguments.get("question", "")).strip()
        if len(question) < 8:
            raise ValueError("question must be at least 8 characters")
        dataset_name = str(arguments.get("dataset") or "demo")
        dataset = self.warehouse.get(dataset_name)
        outcomes = self.orchestrator.start_all(question, dataset, pace_ms=0)
        parts = []
        ranking = comparison = None
        for index, outcome in enumerate(outcomes):
            events = self.events.read(outcome.run_id)
            if index == 0:
                ranking = next((e.payload for e in events if e.type == "ranking.computed"), None)
                comparison = next(
                    (e.payload for e in events if e.type == "comparison.computed"), None
                )
            parts.append({
                "run_id": outcome.run_id,
                "status": outcome.status.value,
                "dataset": dataset_name,
                "answer": outcome.answer.model_dump() if outcome.answer else None,
                "receipt_hash": outcome.receipt.receipt_hash if outcome.receipt else None,
                "verdicts": [e.payload for e in events if e.type == "verdict.rendered"],
                "rulings": [e.payload for e in events if e.type == "adjudication.ruled"],
            })

        result = {**parts[0], "parts": parts, "ranking": ranking, "comparison": comparison}
        incomplete = any(o.answer is None or o.receipt is None for o in outcomes)
        missing_comparison = is_comparison_question(question) and comparison is None
        if (len(parts) > 1 and incomplete) or missing_comparison:
            result.update(status="ESCALATED", answer=None)
        return result

    def _verify_receipt(self, arguments: dict[str, Any]) -> dict[str, Any]:
        raw = arguments.get("receipt")
        if not isinstance(raw, dict):
            raise ValueError("receipt must be a JSON object")
        receipt = Receipt.model_validate(raw)
        dataset = self.warehouse.get(
            next(
                (
                    info.name
                    for info in self.warehouse.list()
                    if info.sha256 == receipt.dataset_sha256
                ),
                receipt.dataset,
            )
        )
        from .config import bundled_receipt_public_key

        checks = verify_receipt(
            receipt,
            dataset,
            key=self.settings.receipt_key or bundled_receipt_public_key(),
            approved_definitions=self.settings.approved_definition_set() or None,
            reconciliation=self.settings.reconciliation_totals() or None,
            oracle=self.settings.load_oracle(),
            oracle_db=self.settings.load_oracle_db(),
            require_oracle=self.settings.require_oracle,
            require_signature=bool(self.settings.receipt_key),
            tolerance=self.settings.tolerance_policy(),
        )
        return {
            "ok": all(check.ok for check in checks),
            "external_truth": receipt.effective_external_truth,
            "checks": [
                {"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks
            ],
        }


def _result(msg_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _content(text: str, is_error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def serve(settings: Settings | None = None) -> int:
    """Read JSON-RPC from stdin, write responses to stdout, log to stderr."""
    server = MCPServer(settings)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps(_error(None, -32700, "parse error")), flush=True)
            continue
        try:
            response = server.handle(message)
        except Exception as exc:  # noqa: BLE001 - never take the server down
            response = _error(message.get("id"), -32603, f"internal error: {exc}")
        if response is not None:
            print(json.dumps(response), flush=True)
    return 0
