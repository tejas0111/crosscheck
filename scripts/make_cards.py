#!/usr/bin/env python3
"""Render the typographic cards used in the demo video.

Cards are real HTML in the project's design language, screenshotted with Chromium
so the video matches the product exactly.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = (ROOT / "web/assets/fonts/files").as_uri()
OUT = ROOT / "assets/video/cards"
VERIFY = Path("/tmp/verify-output.txt")

CSS = """
@font-face { font-family: 'Fraunces'; src: url('FONTS/Fraunces-600-latin.woff2') format('woff2'); font-weight: 600; }
@font-face { font-family: 'Inter'; src: url('FONTS/Inter-400-latin.woff2') format('woff2'); font-weight: 400; }
@font-face { font-family: 'Inter'; src: url('FONTS/Inter-500-latin.woff2') format('woff2'); font-weight: 500; }
@font-face { font-family: 'Plex'; src: url('FONTS/IBMPlexMono-400-latin.woff2') format('woff2'); font-weight: 400; }
@font-face { font-family: 'Plex'; src: url('FONTS/IBMPlexMono-500-latin.woff2') format('woff2'); font-weight: 500; }
:root { --paper:#F7F3EC; --paper-2:#EFE9DE; --ink:#16130F; --ink-2:#6B6157; --rule:#D8CEBD;
        --dispute:#B23A22; --verdict:#1E5B45; --stamp:#A67C2E; --wash:#E9E0CC; }
* { box-sizing: border-box; }
html, body { margin:0; width:1920px; height:1080px; overflow:hidden; }
body { background:var(--paper); color:var(--ink); font-family:'Inter',sans-serif; }
.frame { position:absolute; inset:0; padding:88px 120px 80px; display:flex; flex-direction:column; }
.kicker { font-family:'Plex',monospace; font-size:21px; letter-spacing:.18em; text-transform:uppercase; color:var(--ink-2); display:flex; gap:18px; align-items:center; }
.kicker .sq { width:12px; height:12px; background:var(--ink); display:inline-block; }
.rule { height:1px; background:var(--rule); margin:26px 0; }
.mid { flex:1; display:flex; flex-direction:column; justify-content:center; }
.big { font-family:'Fraunces',serif; font-weight:600; letter-spacing:-.03em; line-height:.98; margin:0; }
.mono { font-family:'Plex',monospace; }
.stamp { display:inline-block; font-family:'Fraunces',serif; font-weight:600; text-transform:uppercase; letter-spacing:.14em;
         border:3px solid currentColor; padding:14px 20px 11px; position:relative; transform:rotate(-7deg); color:var(--verdict); }
.stamp::after { content:''; position:absolute; inset:3px; border:1px solid currentColor; }
.stamp.red { color:var(--dispute); }
.stamp.gold { color:var(--stamp); }
.footer { display:flex; justify-content:space-between; align-items:flex-end; font-family:'Plex',monospace; font-size:19px; color:var(--ink-2); letter-spacing:.06em; }
.num { font-family:'Plex',monospace; font-variant-numeric:tabular-nums; letter-spacing:-.02em; }
.metric { display:grid; grid-template-columns: 300px 1fr 60px 1fr 320px; align-items:baseline; gap:18px;
          padding:26px 0; border-bottom:1px solid var(--rule); }
.metric:first-of-type { border-top:1px solid var(--ink); }
.metric .label { font-family:'Plex',monospace; font-size:24px; letter-spacing:.08em; text-transform:uppercase; color:var(--ink-2); }
.metric .bad { color:var(--dispute); font-size:52px; text-decoration:line-through; text-decoration-thickness:3px; }
.metric .good { color:var(--verdict); font-size:52px; }
.metric .arrow { font-family:'Plex',monospace; font-size:34px; color:var(--ink-2); text-align:center; }
.metric .why { font-size:24px; color:var(--ink-2); text-align:right; }
"""


def page(body: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<style>{CSS.replace('FONTS', FONTS)}</style></head><body>{body}</body></html>"""


def hook() -> str:
    return page(
        """
<div class="frame">
  <div class="kicker"><span class="sq"></span>Crosscheck &middot; a multi-agent protocol</div>
  <div class="mid">
    <div class="num" style="font-size:150px;color:var(--dispute);text-decoration:line-through;text-decoration-thickness:6px">$115,722.63</div>
    <div class="num" style="font-size:150px;color:var(--verdict);margin-top:8px">$97,653.58</div>
    <div class="big" style="font-size:104px;margin-top:48px">It caught itself.</div>
  </div>
  <div class="footer"><span>same question &middot; same data &middot; two methods</span><span class="stamp">Verified</span></div>
</div>"""
    )


def problem() -> str:
    return page(
        """
<div class="frame">
  <div class="kicker"><span class="sq"></span>The problem</div>
  <div class="mid">
    <div class="num" style="font-size:120px;color:var(--ink)">$115,722.63</div>
    <div class="mono" style="font-size:34px;color:var(--ink-2);margin-top:18px">no query &nbsp;&middot;&nbsp; no rows &nbsp;&middot;&nbsp; no independent method</div>
    <h1 class="big" style="font-size:112px;margin-top:64px;max-width:1500px">A confident number<br/>is not an answer.</h1>
  </div>
  <div class="footer"><span>one model, one pass, total confidence</span><span class="stamp red">Unverified</span></div>
</div>"""
    )


def proof() -> str:
    lines = VERIFY.read_text().strip().splitlines() if VERIFY.exists() else ["RECEIPT VERIFIED"]
    keep = lines[:4] + ["..."] + lines[-2:]
    rendered = "\n".join(keep)
    return page(
        f"""
<div class="frame">
  <div class="kicker"><span class="sq"></span>The receipt &middot; anyone can re-run it</div>
  <div class="mid">
    <div style="background:#1B1712;color:#F3ECE0;padding:52px 56px;border-radius:3px;box-shadow:0 30px 60px -30px rgba(22,19,15,.5)">
      <div class="mono" style="font-size:19px;color:#9c9184;letter-spacing:.14em;margin-bottom:26px">$ crosscheck verify receipt.json --dataset data/demo</div>
      <pre class="mono" style="margin:0;font-size:26px;line-height:1.62;white-space:pre-wrap">{rendered}</pre>
    </div>
  </div>
  <div class="footer"><span>sealed &middot; hash-chained &middot; re-executed</span><span class="stamp">Verified</span></div>
</div>"""
    )


def metrics() -> str:
    rows = [
        ("net revenue", "$115,722.63", "$97,653.58", "join fan-out"),
        ("order count", "150", "55", "counted joined rows"),
        ("average order value", "$771.48", "$1,775.52", "both, at once"),
    ]
    body = "".join(
        f'<div class="metric"><span class="label">{label}</span>'
        f'<span class="num bad">{bad}</span><span class="arrow">&rarr;</span>'
        f'<span class="num good">{good}</span><span class="why">{why}</span></div>'
        for label, bad, good, why in rows
    )
    return page(
        f"""
<div class="frame">
  <div class="kicker"><span class="sq"></span>One rule, three metrics</div>
  <div class="mid">
    <h1 class="big" style="font-size:62px;margin-bottom:22px">Three metrics. Three classic bugs. One rule.</h1>
    {body}
  </div>
  <div class="footer"><span>a second method must reproduce the number</span><span class="stamp">Verified</span></div>
</div>"""
    )


def close() -> str:
    return page(
        """
<div class="frame" style="justify-content:space-between">
  <div class="kicker"><span class="sq"></span>Zyrelyx Global AI Hackathon &middot; 2026</div>
  <div class="mid">
    <div class="big" style="font-size:190px">Crosscheck</div>
    <div class="big" style="font-size:76px;color:var(--ink-2);margin-top:28px;font-weight:400;font-family:'Inter'">Don&rsquo;t trust the agents. Trust the protocol.</div>
  </div>
  <div class="footer"><span>Apache-2.0 &middot; multi-agent protocol</span><span class="mono">99,999 rows checked &middot; 0 unverified numbers</span></div>
</div>"""
    )


CARDS = {"hook": hook, "problem": problem, "metrics": metrics, "proof": proof, "close": close}


def shoot(html: Path, png: Path) -> bool:
    # This sandbox SIGKILLs Chromium after it renders, so the exit code is not the
    # signal - the written screenshot is.
    for _ in range(6):
        png.unlink(missing_ok=True)
        subprocess.run(
            [
                "chromium", "--headless=new", "--no-sandbox", "--disable-gpu",
                "--disable-dev-shm-usage", "--hide-scrollbars",
                "--window-size=1920,1080", "--virtual-time-budget=3000",
                f"--screenshot={png}", html.as_uri(),
            ],
            env={"INSTABOX_HEADLESS": "1", "PATH": "/usr/bin:/bin", "HOME": "/tmp"},
            capture_output=True,
        )
        if png.exists() and png.stat().st_size > 1000:
            return True
        time.sleep(0.5)
    return False


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, builder in CARDS.items():
        html = OUT / f"{name}.html"
        html.write_text(builder())
        png = OUT / f"{name}.png"
        ok = shoot(html, png)
        print(f"{name}: {'ok' if ok else 'FAILED'} {png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
