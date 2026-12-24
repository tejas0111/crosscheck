"""The heterogeneous adversarial suite stays green as a regression guard.

One seed over all opening families is enough to catch a regression in the
acceptance gate without slowing the main suite down.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from crosscheck.config import Settings
from crosscheck.events import EventStore
from crosscheck.orchestrator import Orchestrator
from crosscheck.store import RunStore
from crosscheck.synthetic import synthetic_warehouse
from crosscheck.tools.recompute import recompute_metric


def _suite():
    path = Path(__file__).resolve().parents[1] / "scripts" / "adversarial_eval.py"
    spec = importlib.util.spec_from_file_location("adversarial_eval", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_all_twenty_adversarial_openings_are_valid_sql():
    """A harness typo must not be misreported as a protocol failure."""
    from crosscheck.tools.sql import SQLSandbox

    suite = _suite()
    dataset, _ = synthetic_warehouse(1)
    with SQLSandbox(dataset) as sandbox:
        for _name, (_family, sql) in suite.OPENINGS.items():
            sandbox.execute(sql)  # raises SQLError on a bad opening query


def test_adversarial_question_has_nonzero_truth_and_a_reachable_correct_answer():
    """The 20-family suite must not be vacuous on empty quarter data."""
    from crosscheck.tools.sql import SQLSandbox

    suite = _suite()
    for seed in range(1, 6):
        dataset, _ = synthetic_warehouse(seed)
        truth = float(recompute_metric(dataset, metric="revenue", **suite.FILTERS)["value"])
        assert truth > 0, f"seed {seed} has no Q3 2026 revenue"
        with SQLSandbox(dataset) as sandbox:
            rigorous = float(sandbox.execute(suite.RIGOROUS).scalar() or 0.0)
        assert abs(rigorous - truth) <= 0.011


def test_documented_adversarial_totals_match_script():
    """The published adversarial counts must match the script's live output."""
    import subprocess
    import sys

    script = Path(__file__).resolve().parents[1] / "scripts" / "adversarial_eval.py"
    proc = subprocess.run(
        [sys.executable, str(script), "--seeds", "1"],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = proc.stdout.splitlines()[-1]
    assert "16 accepted-correct (15 after a dispute), 0 accepted-wrong" in summary
    assert "1 escalated, 3 rejected-at-tool, 0 failed" in summary


def test_twenty_heterogeneous_wrong_openings_yield_no_false_accept():
    suite = _suite()
    assert len(suite.OPENINGS) == 20
    dataset, _ = synthetic_warehouse(1)
    truth = float(recompute_metric(dataset, metric="revenue", **suite.FILTERS)["value"])
    for name, (_family, sql) in suite.OPENINGS.items():
        try:
            outcome = suite.run_with_opening(
                Orchestrator(Settings(), EventStore(), RunStore()), dataset, sql
            )
        except Exception:  # noqa: BLE001 - tool rejection is a safe outcome
            continue
        if outcome.answer is not None:
            assert abs(outcome.answer.value - truth) <= 0.011, name
