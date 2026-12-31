"""GitHub Pages build: landing, demo replay, docs and verifier notes are static."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_pages_build_rewrites_routes_and_ships_assets(tmp_path):
    out = tmp_path / "_site"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_pages.py"),
            "--out",
            str(out),
            "--base-path",
            "/crosscheck",
            "--site-url",
            "https://tejas0111.github.io/crosscheck",
        ],
        check=True,
        cwd=ROOT,
    )
    index = (out / "index.html").read_text(encoding="utf-8")
    assert "{{BASE_URL}}" not in index
    assert 'href="/crosscheck/assets/styles.css"' in index
    assert 'data-replay="/crosscheck/assets/demo-run.json"' in index
    assert 'href="/crosscheck/demo/"' in index
    assert 'href="/crosscheck/verify/"' in index
    assert 'href="/crosscheck/guide/architecture/"' in index
    assert 'href="/crosscheck/console?' not in index
    assert "https://tejas0111.github.io/crosscheck" in index
    demo = (out / "demo" / "index.html").read_text(encoding="utf-8")
    assert "The catch, on the record." in demo
    assert 'data-replay="/crosscheck/assets/demo-run.json"' in demo
    assert 'src="/crosscheck/assets/demo.mp4"' in demo
    for page in (index, demo):
        before_replay = page.split('data-replay=', 1)[0]
        for evidence in ("report", "events.json"):
            assert f'/api/runs/run_9be9faf8b3f3-p2/{evidence}"' in before_replay
        for detail in ("March", "$19,201", "orders with refunds", "$8,782.67", "$27,983.67"):
            assert detail in before_replay
        assert 'href="/crosscheck/guide/getting-started/"' in page
    assert '/verify.html?run=run_9be9faf8b3f3-p2"' in index
    assert '/api/runs/run_f937de1c17e2/report"' in demo
    assert "Crosscheck initially selected the revenue column" in demo
    assert (out / "verify" / "index.html").exists()
    assert "Try to forge a receipt." in (out / "verify" / "index.html").read_text()
    assert (out / "guide" / "index.html").exists()
    assert (out / "guide" / "architecture" / "index.html").exists()
    assert (out / "assets" / "demo-run.json").exists()
    assert (out / "assets" / "sample-receipt.json").exists()
    assert (out / "assets" / "demo.mp4").exists()
    assert (out / ".nojekyll").exists()
    assert (out / "404.html").exists()
