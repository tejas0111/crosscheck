"""Loopback chat completions for one scripted model simulation, not a real LLM."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from .agents.analyst import naive_revenue_sql, rigorous_revenue_sql

QUESTION = "What was net revenue in Q3 for enterprise customers?"
_FILTERS = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
_NET = 97653.58

# Correlated sums per order instead of joining two pre-aggregated tables.
_DERIVATION = """SELECT ROUND(SUM(
    (SELECT SUM(qty * unit_price) FROM order_items WHERE order_id = o.order_id)
    - COALESCE((SELECT SUM(amount) FROM refunds WHERE order_id = o.order_id), 0)
), 2) AS net_revenue
FROM orders o
WHERE o.segment = 'enterprise' AND o.created_at BETWEEN '2026-07-01' AND '2026-09-30'"""


def _reply(system: str, user: str) -> dict[str, object]:
    if system.startswith("You are the Planner in Crosscheck"):
        return {
            "sub_questions": [
                {"id": "sq-1", "question": QUESTION, "metric": "revenue", "filters": _FILTERS}
            ],
            "success_criteria": "An independent row-level calculation must agree.",
        }
    if system.startswith("You are the Analyst in Crosscheck"):
        retry = "A previous attempt was rejected with this critique:" in user
        value = _NET if retry else 999.0  # Deliberately contradict the first SQL artifact.
        return {
            "claim": f"Net revenue is ${value:,.2f}",
            "value": value,
            "unit": "USD",
            "method": "sql",
            "sql": rigorous_revenue_sql(_FILTERS) if retry else naive_revenue_sql(_FILTERS),
            "reasoning": "Aggregate per order before joining." if retry else "Join detail rows.",
        }
    if system.startswith("You are the Verifier in Crosscheck"):
        agrees = f"Analyst claim: {_NET} via SQL." in user
        return {
            "agrees": agrees,
            "value": _NET,
            "method": "recompute",
            "reasoning": "Per-order totals agree." if agrees else "The join repeats item rows.",
            "model_derivation": {"sql": _DERIVATION},
        }
    if system.startswith("You are the Adjudicator in Crosscheck"):
        return {
            "culprit": "analyst",
            "actionable": True,
            "critique": (
                "The join multiplies rows ($115,722.63 vs $97,653.58). "
                "Aggregate items and refunds per order before joining."
            ),
        }
    raise ValueError("Unknown demo role")


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass  # Keep the demo output free of HTTP access logs.

    def do_POST(self) -> None:
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_000_000:
                raise ValueError
            system, user = json.loads(self.rfile.read(length))["messages"]
            if system["role"] != "system" or user["role"] != "user":
                raise ValueError
            content = json.dumps(_reply(system["content"], user["content"]))
        except (ValueError, TypeError, KeyError, AttributeError):
            self.send_error(400, "Expected a Crosscheck demo prompt")
            return
        message = {"role": "assistant", "content": content}
        body = json.dumps(
            {
                "id": "chatcmpl-scripted",
                "object": "chat.completion",
                "created": 0,
                "model": "scripted",
                "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@dataclass(frozen=True)
class ScriptedServer:
    url: str


@contextmanager
def scripted_server() -> Iterator[ScriptedServer]:
    """Serve the scripted simulation on a temporary loopback port for this block."""
    with ThreadingHTTPServer(("127.0.0.1", 0), _Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield ScriptedServer(f"http://127.0.0.1:{server.server_port}/v1")
        finally:
            server.shutdown()
            thread.join()
