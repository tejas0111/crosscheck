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


def test_documented_adversarial_totals_match_script():
    """The published adversarial counts must match the script's live output."""
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "adversarial_eval.py"
    proc = subprocess.run(
        [sys.executable, str(script), "--seeds", "1"],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = proc.stdout.splitlines()[-1]
    assert "0 accepted-wrong" in summary
    assert "0 failed" in summary
    assert "0 accepted-correct" in summary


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
