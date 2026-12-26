"""The console formats values by unit (USD, %, counts, hours), not always dollars."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore

JS = Path("web/assets/console.js").read_text()
JS_VERIFIER = Path("web/assets/verifier.js").read_text()


def _node_format(value, unit, display):
    source = JS
    pieces = [
        re.search(r"const money = .*", source).group(0),
        re.search(r"const plain = .*", source).group(0),
        re.search(r"function formatValue\(.*?\n\}", source, re.DOTALL).group(0),
    ]
    call = (
        f"formatValue({json.dumps(value)}, {json.dumps(unit)}, "
        f"{json.dumps(display)})"
    )
    script = "\n".join(pieces) + f"\nconsole.log({call});"
    out = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True
    ).stdout.strip()
    return out


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_console_formats_percent_counts_hours_and_dollars():
    assert _node_format(3.72, "%", "") == "3.72%"
    assert _node_format(97653.58, "USD", "") == "$97,653.58"
    assert _node_format(4, "tickets", "") == "4 tickets"
    assert _node_format(8.5, "hours", "") == "8.5 hours"
    assert _node_format(3.72, "%", "3.72%") == "3.72%"


def test_console_uses_answer_unit_and_display_everywhere():
    assert "function formatValue(value, unit, display)" in JS
    assert 'answer.display' in JS and 'answer.unit' in JS
    assert "money.format(answer.value)" not in JS
    assert "money.format(row.value)" not in JS
    assert "money.format(part.answer.value)" not in JS
    assert 'detail.ranking.unit' in JS
    assert "renderComparison({ labels, values, delta, pct_change, parts, unit })" in JS
    assert (
        "renderSeries({ year, frequency, first, last, change, pct_change, "
        "direction, points, unit })" in JS
    )


def _run(question, tmp_path):
    settings = Settings(db_path=str(tmp_path / "r.db"), data_dir=str(tmp_path / "var"))
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    orchestrator = Orchestrator(settings, events, runs)
    outcomes = orchestrator.start_all(question, demo_dataset(), pace_ms=0)
    return outcomes, events


def test_comparison_and_ranking_payloads_carry_unit(tmp_path):
    outcomes, events = _run(
        "Compare refund rate for enterprise and smb in Q3", tmp_path
    )
    assert all(o.answer is not None for o in outcomes)
    compare = next(
        e.payload for e in events.read(outcomes[0].run_id) if e.type == "comparison.computed"
    )
    assert compare["unit"] == "%"
    outcomes, events = _run(
        "Which segment had the highest refund rate in Q3?", tmp_path / "rank"
    )
    rank = next(
        e.payload for e in events.read(outcomes[0].run_id) if e.type == "ranking.computed"
    )
    assert rank["unit"] == "%"


def test_series_payload_carries_unit(tmp_path):
    outcomes, events = _run(
        "What was the monthly trend of net revenue in 2026 for enterprise customers?",
        tmp_path,
    )
    series = next(
        e.payload for e in events.read(outcomes[0].run_id) if e.type == "series.computed"
    )
    assert series["unit"] == "USD"


def test_how_did_and_what_was_change_phrasings(tmp_path, capsys, monkeypatch):
    from crosscheck import cli

    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    for question in (
        "How did net revenue change from Q2 to Q3 for enterprise customers?",
        "What was the change in net revenue from Q2 to Q3 for enterprise customers?",
    ):
        assert cli.main(["run", question]) == 0
        out = capsys.readouterr().out
        assert "comparison: Q2 2026 $51,367.48 -> Q3 2026 $97,653.58" in out


def test_percent_comparison_reports_percentage_points(tmp_path, capsys, monkeypatch):
    from crosscheck import cli

    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["run", "Compare refund rate for enterprise and smb in Q3"]) == 0
    out = capsys.readouterr().out
    assert (
        "comparison: enterprise 3.72% -> smb 4.59% (change +0.87 pp, 23.30%)" in out
    )


def test_percent_ranking_and_series_keep_units(tmp_path, capsys, monkeypatch):
    from crosscheck import cli

    settings = Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "var"))
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["run", "Which segment had the highest refund rate in Q3?"]) == 0
    out = capsys.readouterr().out
    assert "ranking: 1. smb: 4.59%" in out
    assert "2. enterprise: 3.72%" in out
    assert cli.main([
        "run", "What was the monthly trend of refund rate in 2026 for enterprise customers?"
    ]) == 0
    out = capsys.readouterr().out
    assert "series: Jan 2026 4.42% -> Dec 2026 0.96%" in out
    assert "change -3.46 pp" in out


def test_console_marks_percent_deltas_as_percentage_points():
    assert 'unit === "%"' in JS
    assert " pp" in JS


def test_comparison_percent_change_uses_precise_totals(tmp_path):
    outcomes, events = _run("Compare refund rate for enterprise and smb in Q3", tmp_path)
    payload = next(
        e.payload for e in events.read(outcomes[0].run_id) if e.type == "comparison.computed"
    )
    # Rounded rates (3.72 -> 4.59) would say 23.39%; exact totals say 23.30%.
    assert payload["pct_change"] == pytest.approx(23.2994, abs=0.001)
    assert payload["pct_change"] != 23.39


def test_console_retries_entity_comparisons_and_labels_points():
    assert '[compare entities=' in JS
    assert 'pp`' in JS or "} pp" in JS
    duckdb_doc = Path("docs/DUCKDB.md").read_text()
    assert "verify --receipt" not in duckdb_doc


def test_console_summary_uses_ranking_winner_not_first_part():
    assert "function showDerivedSummary(detail)" in JS
    assert "verified ranking · top:" in JS
    assert "showDerivedSummary(detail);" in JS
    load_parts = JS.split("async function loadParts", 1)[1]
    assert load_parts.index("showDerivedSummary(detail);") < load_parts.index("if (detail.series)")


def test_ranking_parts_poll_until_ranking_is_sealed():
    assert 'criteria.includes("[rank=") ? 120' in JS
    load_parts = JS.split("async function loadParts", 1)[1]
    assert "const hasRanking" in load_parts
    assert "!detail.comparison && !hasRanking" in load_parts


def test_comparison_confidence_includes_positive_percent_sign():
    summary = JS.split("function showDerivedSummary", 1)[1].split("function showOutcome", 1)[0]
    assert 'pct_change > 0 ? "+" : ""' in summary
    assert "verified comparison · change" in summary


def test_console_docket_shows_the_run_id_not_the_dataset_hash():
    assert "payload.dataset_sha256.slice" not in JS
    assert "ev.run_id || state.runId" in JS
    assert '$("#d-run").textContent = body.run_id;' in JS


def test_verifier_clears_stale_success_while_rechecking():
    assert 'verdict.textContent = "Checking the receipt..."' in JS_VERIFIER
