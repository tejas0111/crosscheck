#!/usr/bin/env python3
"""Write the published demo cuts with a truthful provenance badge burned in.

The hero cut and its short version now replay a live run of a free model
(cheaperinference/beam-contributor via FreeAI, model_mode online). The badge
says so on every frame. The 3-minute technical walkthrough was recorded under
the offline policy and keeps its own "OFFLINE POLICY - NO MODEL KEY" badge.

Pipeline order (reproducible):
    python scripts/make_video.py                 # renders assets/video/crosscheck-demo-90s.mp4
    python scripts/make_video.py --exclude ledger --reuse --out crosscheck-demo-60s.mp4
    python scripts/badge_videos.py               # badges the raw renders into docs/demo/
    python scripts/make_subtitles.py demo demo-60s
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "docs" / "demo"
RAW = ROOT / "assets" / "video"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LIVE_TEXT = "LIVE FREE MODEL - BEAM-CONTRIBUTOR - MODEL_MODE ONLINE"

# published name -> (raw render, badge text)
JOBS = {
    "crosscheck-demo.mp4": (RAW / "crosscheck-demo-90s.mp4", LIVE_TEXT),
    "crosscheck-demo-60s.mp4": (RAW / "crosscheck-demo-60s.mp4", LIVE_TEXT),
}


def badge_filter(text: str) -> str:
    return (
        f"drawtext=fontfile={FONT}:text='{text}':fontsize=26:fontcolor=white:"
        "x=w-tw-48:y=42:box=1:boxcolor=black@0.72:boxborderw=14"
    )


def main() -> int:
    for name, (source, text) in JOBS.items():
        if not source.exists():
            raise SystemExit(f"missing raw render: {source}")
        out = DEMO / name
        temp = out.with_name(out.stem + "-badged.mp4")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(source), "-vf", badge_filter(text),
                "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                "-c:a", "copy", "-movflags", "+faststart",
                str(temp),
            ],
            check=True,
        )
        temp.replace(out)
        print(f"badged {name} from {source.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
