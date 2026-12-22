#!/usr/bin/env python3
"""Capture frames of a live page over the Chrome DevTools Protocol.

Used to record the console during a real run for the demo video. Requires a
Chromium on PATH; runs headless (INSTABOX_HEADLESS=1 on this sandbox).

    python scripts/capture.py --url "http://localhost:8000/console?autorun=1&pace=420" \
        --out /tmp/frames --fps 6 --max-seconds 30
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect


class CDP:
    def __init__(self, ws_url: str) -> None:
        self.ws = connect(ws_url, max_size=80_000_000)
        self.msg_id = 0

    def call(self, method: str, **params):
        self.msg_id += 1
        self.ws.send(json.dumps({"id": self.msg_id, "method": method, "params": params}))
        while True:
            message = json.loads(self.ws.recv())
            if message.get("id") == self.msg_id:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message.get("result", {})

    def eval(self, expression: str):
        result = self.call(
            "Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True
        )
        return result.get("result", {}).get("value")

    def close(self) -> None:
        self.ws.close()


def page_target(port: int) -> str:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2) as response:
                targets = json.load(response)
            for target in targets:
                if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                    return str(target["webSocketDebuggerUrl"])
        except Exception:  # noqa: BLE001 - browser is still starting
            pass
        time.sleep(0.15)
    raise RuntimeError("chromium did not expose a page target")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--out", default="/tmp/frames")
    parser.add_argument("--fps", type=float, default=6)
    parser.add_argument("--max-seconds", type=float, default=30)
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=1000)
    parser.add_argument("--port", type=int, default=9222)
    parser.add_argument(
        "--wait-for", default="", help="JS expression that becomes true when the run is done"
    )
    args = parser.parse_args()

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    env = dict(os.environ, INSTABOX_HEADLESS="1")
    log_file = open(out / "chromium.log", "wb")  # noqa: SIM115 - closed after the process
    browser = subprocess.Popen(
        [
            "chromium",
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            f"--window-size={args.width},{args.height}",
            f"--user-data-dir=/tmp/chrome-profile-{os.getpid()}",
            f"--remote-debugging-port={args.port}",
            args.url,
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=log_file,
    )
    try:
        cdp = CDP(page_target(args.port))
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        time.sleep(1.5)

        interval = 1.0 / args.fps
        started = time.monotonic()
        done_at: float | None = None
        frame = 0
        while time.monotonic() - started < args.max_seconds:
            shot = cdp.call("Page.captureScreenshot", format="png")
            (out / f"frame_{frame:04d}.png").write_bytes(base64.b64decode(shot["data"]))
            frame += 1
            if args.wait_for and done_at is None and cdp.eval(args.wait_for):
                done_at = time.monotonic()
            if done_at is not None and time.monotonic() - done_at > 2.5:
                break
            time.sleep(interval)
        events = cdp.eval("document.querySelectorAll('.event').length")
        errors = cdp.eval("document.querySelector('#run-status')?.textContent")
        print(f"captured {frame} frames; cards={events}; status={errors}")
        cdp.close()
    finally:
        log_file.close()
        browser.terminate()
        try:
            browser.wait(timeout=5)
        except subprocess.TimeoutExpired:
            browser.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
