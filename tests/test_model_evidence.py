"""The real-model evidence report must be readable, honest and reproducible."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def _module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "model_evidence.py"
    spec = importlib.util.spec_from_file_location("model_evidence", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_event_summary_counts_calls_corrections_retries_and_verdicts():
    module = _module()
    events = [
        {"type": "model.called", "payload": {"role": "planner", "tokens": 100}},
        {"type": "model.called", "payload": {"role": "analyst", "tokens": 250}},
        {"type": "claim.corrected", "payload": {"stated": 0.0, "artifact": 12.5, "unit": "USD"}},
        {"type": "verdict.rendered", "payload": {"kind": "DISPUTED"}},
        {"type": "retry.requested", "payload": {}},
        {"type": "adjudication.ruled", "payload": {}},
        {"type": "unrelated", "payload": {}},
    ]
    summary = module._events_summary(events)
    assert summary["model_calls"] == 2
    assert summary["roles"] == ["analyst", "planner"]
    assert summary["tokens"] == 350
    assert summary["corrections"] == [{"stated": 0.0, "artifact": 12.5, "unit": "USD"}]
    assert summary["verdicts"] == ["DISPUTED"]
    assert summary["retries"] == 1
    assert summary["adjudications"] == 1


def test_result_text_prefers_ranking_and_comparison_over_part_answer():
    module = _module()
    detail = {
        "answer": {"display": "$91,362.19 (part 1)"},
        "ranking": {
            "dimension": "region",
            "direction": "highest",
            "ranking": [
                {"label": "EMEA", "value": 110155.17},
                {"label": "NA", "value": 91362.19},
            ],
        },
    }
    assert "EMEA 110,155.17" in module._result_text(detail)
    comparison = {
        "answer": {"display": "$97,653.58 (part 1)"},
        "comparison": {
            "labels": ["enterprise", "smb"],
            "values": [97653.58, 88172.1],
            "delta": -9481.48,
        },
    }
    text = module._result_text(comparison)
    assert "enterprise 97,653.58" in text and "delta -9,481.48" in text
    series = {
        "answer": {"display": "$30,357.75 (part 1)"},
        "series": {
            "points": [{"value": 1.0}] * 12,
            "first": 100.0,
            "last": 250.0,
            "change": 150.0,
            "direction": "up",
        },
    }
    text = module._result_text(series)
    assert "monthly trend" in text and "12 points" in text and "(up)" in text
    assert module._result_text({"answer": {"display": "55 orders"}}) == "55 orders"


def test_markdown_labels_synthetic_limits_and_bundle_verification():
    module = _module()
    payload = {
        "generated_at": "2026-12-29T14:57:29Z",
        "base_url": "https://example.test",
        "service": {"model": "online", "model_name": "demo-model", "warehouse_backend": "duckdb"},
        "summary": {
            "online_runs": 1,
            "completed": 1,
            "escalated": 0,
            "receipts": 1,
            "receipts_reverified_locally": 1,
            "claim_corrections": 1,
            "retries": 0,
            "adjudications": 0,
            "model_calls": 3,
        },
        "runs": [
            {
                "run_id": "run_x",
                "dataset": "demo",
                "question": "q | pipe",
                "status": "COMPLETED",
                "result": "$1.00",
                "events": {"model_calls": 3, "corrections": [{}], "retries": 0},
                "bundle_verify": {"ok": True, "checks_passed": 17, "checks_total": 17},
            }
        ],
    }
    markdown = module.render_markdown(payload)
    assert "VERIFIED (17/17 checks)" in markdown
    assert "q \\| pipe" in markdown
    assert "synthetic" in markdown and "not evidence about real company data" in markdown
    assert "No online run needed a retry in this capture." in markdown
    disputed = dict(payload)
    disputed["runs"] = [
        dict(
            payload["runs"][0],
            run_id="run_disputed",
            events={
                "model_calls": 8,
                "corrections": [{}],
                "retries": 1,
                "verdicts": ["DISPUTED", "ACCEPTED"],
            },
        )
    ]
    text = module.render_markdown(disputed)
    assert "## Adjudicated disputes in online runs" in text
    assert "`run_disputed`" in text and "DISPUTED, ACCEPTED" in text
    # The generated report shipped in docs must stay parseable and agree with its summary.
    shipped = json.loads(Path("docs/model-evidence.json").read_text())
    assert shipped["summary"]["receipts_reverified_locally"] == shipped["summary"]["receipts"]
    assert shipped["summary"]["online_runs"] == len(shipped["runs"]) >= 1
