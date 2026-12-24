#!/usr/bin/env python3
"""Burn a persistent "offline policy" disclosure badge into the demo videos.

Every shipped video was recorded without a model API key. A visible badge keeps
that disclosure on screen even when a clip is watched without its transcript.

    python scripts/badge_videos.py
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "docs" / "demo"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TEXT = "OFFLINE POLICY - NO MODEL KEY"
FILTER = (
    f"drawtext=fontfile={FONT}:text='{TEXT}':fontsize=26:fontcolor=white:"
    "x=w-tw-48:y=42:box=1:boxcolor=black@0.72:boxborderw=14"
)
FILES = (
    "crosscheck-demo.mp4",
    "crosscheck-demo-60s.mp4",
    "crosscheck-walkthrough.mp4",
)


def main() -> int:
    for name in FILES:
        source = DEMO / name
        temp = source.with_name(source.stem + "-badged.mp4")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(source), "-vf", FILTER,
                "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                "-c:a", "copy", "-c:s", "copy", "-movflags", "+faststart",
                str(temp),
            ],
            check=True,
        )
        temp.replace(source)
        print(f"badged {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
