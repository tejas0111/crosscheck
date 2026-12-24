#!/usr/bin/env python3
"""Audit the submission package before hand-off.

Every file the submission references must exist, every local link must resolve,
and the live URL must answer. Exits non-zero if anything is missing, so it can be
part of a release gate.

    python scripts/audit_submission.py
"""

from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBMISSION = ROOT / "submission/SUBMISSION.md"
LIVE_URL = "https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/health"
KNOWN_SUFFIXES = {".md", ".mp4", ".png", ".json", ".py", ".yml", ".yaml", ".toml", ".sh", ".txt"}


def referenced_paths(text: str) -> list[str]:
    found: list[str] = []
    for span in re.findall(r"`([^`]+)`", text):
        span = span.strip()
        if not span or " " in span or span.startswith(("http", "$", "-")):
            continue
        path = Path(span)
        if path.is_absolute() or path.suffix in KNOWN_SUFFIXES or span.startswith("docs/"):
            found.append(span)
    for link in re.findall(r"\]\(([^)]+)\)", text):
        if not link.startswith(("http", "#", "mailto")):
            found.append(link)
    return sorted(set(found))


def main() -> int:
    text = SUBMISSION.read_text()
    failures = 0
    rows = 0
    for reference in referenced_paths(text):
        path = Path(reference)
        target = path if path.is_absolute() else ROOT / path
        ok = target.exists()
        rows += 1
        failures += int(not ok)
        print(f"{'PASS' if ok else 'FAIL'}  {reference}")

    try:
        with urllib.request.urlopen(LIVE_URL, timeout=15) as response:
            live_ok = response.status == 200
    except Exception as exc:  # noqa: BLE001 - report, do not crash
        live_ok = False
        print(f"      ({exc})")
    rows += 1
    failures += int(not live_ok)
    print(f"{'PASS' if live_ok else 'FAIL'}  live URL: {LIVE_URL}")

    print(f"\n{rows - failures}/{rows} references resolve, {failures} missing")
    pending = re.findall(r"\[TO CONFIRM[^\]]*\]", text)
    print(
        f"{'PENDING' if pending else 'PASS'}  "
        f"{len(pending)} publication placeholder(s) in SUBMISSION.md"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
