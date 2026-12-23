#!/usr/bin/env python3
"""Generate captions and transcripts for the demo videos.

The cue timings come from the measured beat durations in the render log, and the
boundaries were cross-checked against scene detection on the finished MP4s. The
captions are therefore real, not a guess: each beat's narration is split into
readable cues and spread across that beat's actual duration.

Writes SRT + VTT + a transcript, and remuxes a soft-subtitle track into the MP4.

    python scripts/make_subtitles.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from make_video import BEATS, BEATS_WALKTHROUGH  # noqa: E402

DEMO = ROOT / "docs/demo"
MAX_WORDS = 11

# Measured beat durations (seconds) from the render log; totals match the MP4s
# (70.73 s and 101.17 s) and several boundaries were confirmed by scene detection.
TIMELINES = {
    "demo": [5.03, 11.33, 11.53, 10.20, 7.37, 6.27, 7.93, 9.00, 4.83],
    "walkthrough": [8.43, 14.37, 12.67, 10.13, 7.93, 8.80, 6.23, 9.17, 8.37, 8.77, 8.17, 7.97, 11.67, 4.83],
}
SOURCES = {"demo": BEATS, "walkthrough": BEATS_WALKTHROUGH}
FILES = {"demo": "crosscheck-demo.mp4", "walkthrough": "crosscheck-walkthrough.mp4"}

# The 60 s cut is the demo without the "problem" beat, rendered from the same
# synthesised speech - so its timeline is the demo's minus that beat.
CUT_BEATS = {"metrics"}  # what the 60 s cut leaves out
SOURCES["demo-60s"] = [beat for beat in BEATS if beat["id"] not in CUT_BEATS]
TIMELINES["demo-60s"] = [
    duration
    for beat, duration in zip(BEATS, TIMELINES["demo"], strict=True)
    if beat["id"] not in CUT_BEATS
]
FILES["demo-60s"] = "crosscheck-demo-60s.mp4"


def split_cues(line: str, max_words: int = MAX_WORDS) -> list[str]:
    """Split narration into readable cues, preferring sentence boundaries."""
    sentences = [s.strip() for s in line.replace(" - ", ", ").split(". ") if s.strip()]
    cues: list[str] = []
    for sentence in sentences:
        text = sentence if sentence.endswith(".") else sentence + "."
        words = text.split()
        while len(words) > max_words:
            cues.append(" ".join(words[:max_words]))
            words = words[max_words:]
        if words:
            cues.append(" ".join(words))
    return cues


def timestamp(seconds: float, comma: bool = True) -> str:
    ms = int(round(seconds * 1000))
    h, rest = divmod(ms, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, ms = divmod(rest, 1000)
    sep = "," if comma else "."
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def build(which: str) -> tuple[list[tuple[float, float, str]], float]:
    beats = SOURCES[which]
    durations = TIMELINES[which]
    assert len(beats) == len(durations), f"{which}: {len(beats)} beats vs {len(durations)} durations"
    cues: list[tuple[float, float, str]] = []
    cursor = 0.0
    for beat, duration in zip(beats, durations, strict=True):
        parts = split_cues(beat["line"])
        weights = [max(len(p), 12) for p in parts]
        total = sum(weights)
        offset = cursor + 0.15
        usable = duration - 0.35
        for part, weight in zip(parts, weights, strict=True):
            span = usable * weight / total
            cues.append((offset, min(offset + span - 0.08, cursor + duration - 0.05), part))
            offset += span
        cursor += duration
    return cues, cursor


def srt(cues: list[tuple[float, float, str]]) -> str:
    blocks = []
    for index, (start, end, text) in enumerate(cues, 1):
        blocks.append(f"{index}\n{timestamp(start)} --> {timestamp(end)}\n{text}\n")
    return "\n".join(blocks)


def vtt(cues: list[tuple[float, float, str]]) -> str:
    blocks = ["WEBVTT\n"]
    for index, (start, end, text) in enumerate(cues, 1):
        blocks.append(f"{index}\n{timestamp(start, comma=False)} --> {timestamp(end, comma=False)}\n{text}\n")
    return "\n".join(blocks)


def transcript(which: str, cues: list[tuple[float, float, str]]) -> str:
    lines = [
        f"# Transcript - {FILES[which]}",
        "",
        "Narration with cue timings. The captions are embedded in the MP4 as a soft subtitle",
        "track and exported as `.srt` / `.vtt` next to it.",
        "",
        "| Time | Narration |",
        "| --- | --- |",
    ]
    for start, _, text in cues:
        lines.append(f"| {timestamp(start)[3:8]} | {text} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    selected = tuple(sys.argv[1:]) or ("demo", "walkthrough")
    for which in selected:
        cues, total = build(which)
        video = DEMO / FILES[which]
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(video)],
            capture_output=True, text=True, check=True,
        )
        actual = float(probe.stdout.strip())
        assert abs(actual - total) < 0.5, f"{which}: timeline {total:.2f}s vs video {actual:.2f}s"

        srt_path = video.with_suffix(".srt")
        vtt_path = video.with_suffix(".vtt")
        srt_path.write_text(srt(cues))
        vtt_path.write_text(vtt(cues))
        (DEMO / f"TRANSCRIPT-{which}.md").write_text(transcript(which, cues))

        # Remux a soft subtitle track in place (video and audio are stream-copied).
        captioned = video.with_name(video.stem + "-captioned.mp4")
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(video), "-i", str(srt_path),
             "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text",
             "-metadata:s:s:0", "language=eng", str(captioned)],
            capture_output=True, check=True,
        )
        captioned.replace(video)
        print(f"{which}: {len(cues)} cues, {total:.1f}s -> {srt_path.name}, {vtt_path.name}, soft subs in {video.name}")

    # the web player gets the demo captions too
    if "demo" in selected:
        (ROOT / "web/assets/demo.vtt").write_text(vtt(build("demo")[0]))
    print("wrote web/assets/demo.vtt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
