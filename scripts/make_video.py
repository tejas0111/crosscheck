#!/usr/bin/env python3
"""Assemble the 90-second demo video from real product screenshots.

Pipeline per beat: neural voiceover (edge-tts) -> its measured duration -> a visual
(a typographic card, or a slow vertical pan across a real console screenshot) with a
burned-in caption -> concat -> mux.

    python scripts/make_video.py            # all beats
    python scripts/make_video.py --only wow # one beat

Every number that appears in the visuals comes from the recorded run; nothing is typed
into the frames by hand.
"""

from __future__ import annotations

import argparse
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEO = ROOT / "assets/video"
SHOTS = VIDEO / "shots"
CARDS = VIDEO / "cards"
AUDIO = VIDEO / "audio"
BEATS_DIR = VIDEO / "beats"
FONTS = VIDEO / "fonts"
EDGE_TTS = Path("/data/workspace/tts-venv/bin/edge-tts")
VOICE = "en-US-AndrewNeural"
LEAD = 0.18
TAIL = 0.55
FPS = 30

# (id, line, visual) where visual is ("card", name) or ("shot", file, y0, y1, caption)
BEATS: list[dict] = [
    {
        "id": "hook",
        "line": (
            "This number is going into a board deck. It is wrong by eighteen thousand "
            "and sixty-nine dollars. Crosscheck caught it."
        ),
        "visual": ("card", "hook"),
    },
    {
        "id": "number",
        "line": (
            "An analyst asks for Q3 enterprise revenue. The query joins orders, items and "
            "refunds and reports one hundred fifteen thousand, seven hundred twenty-two "
            "dollars."
        ),
        "visual": ("shot", "state5.png", 0, 0, "A number, and the query that produced it."),
    },
    {
        "id": "catch",
        "line": (
            "A verifier re-derives the same number a different way: raw rows, grouped per "
            "order, no joins. It gets ninety-seven thousand, six hundred fifty-three. Not close."
        ),
        "visual": ("shot", "state9.png", 130, 430, "A second method, not a second opinion."),
    },
    {
        "id": "ruling",
        "line": (
            "The adjudicator reads both artifacts and explains the gap: every refund "
            "duplicated every item row. It names the culprit and asks for a targeted fix."
        ),
        "visual": ("shot", "state14.png", 560, 800, "The ruling cites rows, not vibes."),
    },
    {
        "id": "fix",
        "line": (
            "The analyst retries with a pre-aggregated query. Both methods now agree - and "
            "only now is the number shown."
        ),
        "visual": ("shot", "state25.png", 0, 0, "Accepted only when both methods agree."),
    },
    {
        "id": "receipt",
        "line": (
            "The answer ships with a receipt: both methods, both hashes, the rejected "
            "attempt and the ruling."
        ),
        "visual": ("shot", "state28.png", 60, 480, "Sealed, hash-chained, re-runnable."),
    },
    {
        "id": "ledger",
        "line": (
            "Then the harder case. Both methods agree on one hundred seven thousand, six "
            "hundred fifty-five dollars for Q3 midmarket revenue. A certified ledger total "
            "disagrees, so Crosscheck blocks publication anyway."
        ),
        "visual": ("shot", "ledger-blocked.png", 0, 0, "Both methods agree. The ledger says no - no receipt."),
    },
    {
        "id": "tamper",
        "line": (
            "Or try to forge the receipt: edit the answer, recompute the seal, and re-seal "
            "it. Re-execution catches the forgery and names the failing check."
        ),
        "visual": ("shot", "verify-tamper.png", 0, 0, "A re-sealed forgery fails re-execution."),
    },
    {
        "id": "close",
        "line": "Crosscheck. Don't trust the agents. Trust the protocol.",
        "visual": ("card", "close"),
    },
]


# The 3-minute technical walkthrough (Devpost's "technical walkthrough video").
BEATS_WALKTHROUGH: list[dict] = [
    {
        "id": "w-intro",
        "line": (
            "This is Crosscheck, a multi-agent protocol for answers that can be checked. "
            "A model can be wrong; the protocol is what is right."
        ),
        "visual": ("card", "hook"),
    },
    {
        "id": "w-arch",
        "line": (
            "A run is a protocol, not a chat. The planner decomposes the question. The "
            "analyst proposes a number with executable SQL. The verifier must re-derive it "
            "by a different method. The adjudicator rules when they disagree."
        ),
        "visual": ("card", "architecture"),
    },
    {
        "id": "w-plan",
        "line": (
            "The analyst writes one read-only query, runs it in a sandbox, and claims the "
            "result. The claim is bound to the artifact: if the stated number does not "
            "match what the query returned, the protocol corrects it."
        ),
        "visual": ("shot", "state5.png", 0, 0, "A claim is only admissible with an artifact."),
    },
    {
        "id": "w-challenge",
        "line": (
            "The verifier is forbidden from repeating that method. It walks the raw rows "
            "in Python, groups them per order, and reports what a naive join would have "
            "produced."
        ),
        "visual": ("shot", "state9.png", 0, 0, "A different method, not a second opinion."),
    },
    {
        "id": "w-dispute",
        "line": (
            "Here the two methods disagree by eighteen thousand dollars. The verdict is "
            "disputed. Nothing is published as an answer."
        ),
        "visual": ("shot", "state12.png", 0, 0, "Disagreement is a state, not a paragraph."),
    },
    {
        "id": "w-ruling",
        "line": (
            "The adjudicator compares each number with the evidence, names the join as the "
            "culprit, and writes a targeted critique: pre-aggregate per order."
        ),
        "visual": ("shot", "state14.png", 0, 0, "The ruling cites rows, not vibes."),
    },
    {
        "id": "w-retry",
        "line": "The analyst retries with that critique, and the verifier agrees exactly. Accepted.",
        "visual": ("shot", "state25.png", 0, 0, "Retry, then acceptance - or escalation."),
    },
    {
        "id": "w-receipt",
        "line": (
            "The answer is sealed in a receipt. Anyone can re-run it: verify re-executes "
            "both methods, including the rejected attempt and the ruling."
        ),
        "visual": ("card", "proof"),
    },
    {
        "id": "w-receipt-check",
        "line": (
            "Tamper with one value in the receipt and verification fails: the seal, the "
            "event chain and both methods are checked again."
        ),
        "visual": ("card", "proof"),
    },
    {
        "id": "w-eval",
        "line": (
            "On four hundred plan-built runs the first method was wrong every time, the "
            "protocol caught every dispute, and no wrong answer was accepted."
        ),
        "visual": ("card", "metrics"),
    },
    {
        "id": "w-sources",
        "line": (
            "Point it at CSV, an existing SQLite database or DuckDB. Declare a metric once "
            "and both methods pick it up."
        ),
        "visual": ("card", "architecture"),
    },
    {
        "id": "w-mcp",
        "line": (
            "It is also a tool for other agents: an MCP server exposing ask data, verify "
            "receipt and list datasets."
        ),
        "visual": ("card", "mcp"),
    },
    {
        "id": "w-eng",
        "line": (
            "And the engineering is checkable: a test suite for every protocol invariant, "
            "a CI matrix, Docker, per-run budgets and crash-resume. One command runs "
            "exactly what CI runs."
        ),
        "visual": ("card", "engineering"),
    },
    {
        "id": "w-close",
        "line": "Crosscheck. Don't trust the agents. Trust the protocol.",
        "visual": ("card", "close"),
    },
]


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, **kwargs)


def duration(path: Path) -> float:
    out = run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)]
    ).stdout.decode()
    return float(out.strip())


def image_size(path: Path) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as image:
        return image.size


def synthesize(beat: dict) -> Path:
    out = AUDIO / f"{beat['id']}.mp3"
    if out.exists() and out.stat().st_size > 1000:
        return out
    # edge-tts is a network service: retry transient failures with backoff.
    last: Exception | None = None
    voices = [VOICE, "en-US-BrianNeural", "en-US-AvaNeural"]
    for attempt in range(6):
        try:
            run(
                [
                    str(EDGE_TTS), "--voice", voices[min(attempt, len(voices) - 1)],
                    "--text", beat["line"], "--write-media", str(out),
                ]
            )
            if out.exists() and out.stat().st_size > 1000:
                return out
        except subprocess.CalledProcessError as exc:
            last = exc
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"could not synthesize {beat['id']}") from last


def card_clip(beat: dict, seconds: float, out: Path) -> None:
    _, name = beat["visual"]
    image = CARDS / f"{name}.png"
    fade = 0.28
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(image), "-t", f"{seconds:.3f}",
            "-vf",
            f"scale=1920:1080,format=yuv420p,"
            f"fade=t=in:st=0:d={fade},fade=t=out:st={max(0.0, seconds - fade):.3f}:d={fade}",
            "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", str(out),
        ]
    )


def shot_clip(beat: dict, seconds: float, out: Path, caption_file: Path) -> None:
    _, name, y0, y1, caption = beat["visual"]
    image = SHOTS / name
    width, height = image_size(image)
    assert width == 1920, f"{name} is {width}px wide, expected 1920"
    max_y = max(0, height - 1080)
    y0 = min(y0, max_y)
    y1 = min(y1, max_y)
    caption_file.write_text(caption)
    pan = f"{y0}+({y1}-{y0})*t/{seconds:.3f}"
    drawtext = (
        f"drawtext=fontfile={FONTS / 'Inter-500.ttf'}:textfile={caption_file}:"
        f"fontcolor=0x16130F:fontsize=38:box=1:boxcolor=0xF7F3EC@0.94:boxborderw=22:"
        f"x=(w-text_w)/2:y=h-118:alpha='min(1,max(0,(t-0.35)/0.4))'"
    )
    filtergraph = (
        f"[0:v]scale=1920:-2,crop=1920:1080:0:'{pan}',{drawtext},format=yuv420p[v]"
    )
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(image), "-t", f"{seconds:.3f}",
            "-filter_complex", filtergraph, "-map", "[v]",
            "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", str(out),
        ]
    )


def audio_clip(source: Path, seconds: float, out: Path) -> None:
    lead_ms = int(LEAD * 1000)
    run(
        [
            "ffmpeg", "-y", "-i", str(source),
            "-af", f"adelay={lead_ms}|{lead_ms},apad=pad_dur=3,atrim=0:{seconds:.3f}",
            "-t", f"{seconds:.3f}", "-ar", "48000", "-ac", "2", str(out),
        ]
    )


def build_beat(beat: dict) -> Path:
    voice = synthesize(beat)
    speech = duration(voice)
    seconds = round(speech + LEAD + TAIL, 3)
    out = BEATS_DIR / f"{beat['id']}.mp4"
    wav = BEATS_DIR / f"{beat['id']}.wav"
    caption_file = BEATS_DIR / f"{beat['id']}.txt"
    if beat["visual"][0] == "card":
        card_clip(beat, seconds, out)
    else:
        shot_clip(beat, seconds, out, caption_file)
    audio_clip(voice, seconds, wav)
    print(f"  {beat['id']:<10} speech {speech:5.2f}s -> beat {seconds:5.2f}s")
    return out


def concat(paths: list[Path], out: Path, extra: list[str]) -> None:
    listing = out.with_suffix(".txt")
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in paths))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), *extra, str(out)])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="")
    parser.add_argument("--exclude", default="", help="comma separated beat ids to drop")
    parser.add_argument("--out", default="crosscheck-demo-90s.mp4")
    parser.add_argument("--reuse", action="store_true", help="reuse already rendered beats")
    parser.add_argument("--script", choices=["demo", "walkthrough"], default="demo")
    args = parser.parse_args()
    for directory in (AUDIO, BEATS_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    excluded = {item for item in args.exclude.split(",") if item}
    beats = BEATS_WALKTHROUGH if args.script == "walkthrough" else BEATS
    selected = [
        b
        for b in beats
        if (not args.only or b["id"] == args.only) and b["id"] not in excluded
    ]
    videos, audios = [], []
    print("building beats")
    for beat in selected:
        video = BEATS_DIR / f"{beat['id']}.mp4"
        wav = BEATS_DIR / f"{beat['id']}.wav"
        if not (args.reuse and video.exists() and wav.exists()):
            video = build_beat(beat)
        videos.append(video)
        audios.append(BEATS_DIR / f"{beat['id']}.wav")

    final = VIDEO / args.out
    video_track = VIDEO / "video-track.mp4"
    audio_track = VIDEO / "audio-track.wav"
    concat(videos, video_track, ["-c", "copy"])
    concat(audios, audio_track, ["-c", "copy"])
    run(
        [
            "ffmpeg", "-y", "-i", str(video_track), "-i", str(audio_track),
            "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            "-shortest", str(final),
        ]
    )
    print(f"\nwrote {final}  ({duration(final):.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
