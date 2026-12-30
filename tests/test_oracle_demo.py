"""The one-command oracle path demo seals and re-verifies independent-source evidence."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_oracle_demo_script_runs_independent_source_path():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/oracle_demo.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "assurance: independent-source" in proc.stdout
    assert "oracle agrees: True" in proc.stdout
    assert "RECEIPT VERIFIED" in proc.stdout
    assert "not a real ledger" in proc.stdout
