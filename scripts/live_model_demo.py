#!/usr/bin/env python3
"""Run Crosscheck with a real OpenAI-compatible model (e.g. OpenRouter free tier).

The key is read from the environment only and is never printed or logged.
OpenRouter free models are rate-limited per day; when the quota is exhausted,
the call fails closed unless CROSSCHECK_MODEL_FALLBACK=policy is configured.

Example:
    export CROSSCHECK_MODEL_BASE_URL=https://openrouter.ai/api/v1
    export CROSSCHECK_MODEL_API_KEY=...    # or OPENROUTER_API_KEY
    export CROSSCHECK_MODEL=google/gemma-4-31b-it:free
    python scripts/live_model_demo.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.llm.base import ModelError
from crosscheck.models import RunStatus
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore

DEFAULT_QUESTION = "What was net revenue in Q3 for enterprise customers?"
DEFAULT_MODEL = "google/gemma-4-31b-it:free"


def resolve_config() -> tuple[str, str, str]:
    base = os.environ.get("CROSSCHECK_MODEL_BASE_URL", "").strip()
    key = os.environ.get("CROSSCHECK_MODEL_API_KEY", "").strip()
    model = os.environ.get("CROSSCHECK_MODEL", "").strip()
    if not base and os.environ.get("OPENROUTER_API_KEY"):
        base = "https://openrouter.ai/api/v1"
    if not key:
        key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not model:
        model = os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL)
    return base, key, model


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", default=DEFAULT_QUESTION)
    parser.add_argument("--model", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    base, key, model = resolve_config()
    if args.model:
        model = args.model
    if not base or not key:
        print(
            "No live model configured: set CROSSCHECK_MODEL_BASE_URL and "
            "CROSSCHECK_MODEL_API_KEY (or OPENROUTER_API_KEY).",
            file=sys.stderr if args.json else sys.stdout,
        )
        return 2
    settings = Settings(
        model_base_url=base,
        model_api_key=key,
        model_name=model,
        model_fallback="none",
    )
    events, runs = EventStore(settings.workspace_db_path), RunStore(settings.workspace_db_path)
    try:
        outcome = Orchestrator(settings, events, runs).start(
            args.question, demo_dataset(), pace_ms=0
        )
    except ModelError as exc:
        print(f"Live model call failed: {exc}", file=sys.stderr)
        return 1
    receipt = runs.get_receipt(outcome.run_id)
    if outcome.status is not RunStatus.COMPLETED or receipt is None:
        reason = next(
            (
                e.payload.get("reason") or e.payload.get("error")
                for e in events.read(outcome.run_id)
                if e.type in {"run.escalated", "run.failed"}
            ),
            "",
        )
        print(f"Live model run did not complete: {outcome.status} {reason}", file=sys.stderr)
        return 1
    checks = verify_receipt(receipt, demo_dataset(), events=events)
    verified = all(c.ok for c in checks)
    kinds = [e.type for e in events.read(outcome.run_id)]
    if args.json:
        print(
            json.dumps(
                {
                    "model": model,
                    "model_mode": receipt.model_mode,
                    "question": args.question,
                    "answer": receipt.answer.value,
                    "run_id": outcome.run_id,
                    "events": kinds,
                    "verified": verified,
                    "checks": {c.name: c.ok for c in checks},
                }
            )
        )
    else:
        print(f"model: {model} · model_mode: {receipt.model_mode}")
        print(f"{args.question} -> {receipt.answer.display}")
        print("Events:", " -> ".join(kinds))
        for check in checks:
            print(check.line())
        print("Receipt verification:", "PASS" if verified else "FAIL")
    return 0 if verified and receipt.model_mode == "online" else 1


if __name__ == "__main__":
    raise SystemExit(main())
