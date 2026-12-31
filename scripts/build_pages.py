#!/usr/bin/env python3
"""Build the static GitHub Pages site from web/ (no backend required).

The Pages site serves the landing page, recorded replay, film, docs and a
static verifier explainer. Interactive API routes are rewritten to the
static demo pages; live API/console/tamper-lab run via Docker or the review
deployment.
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SITE = "https://tejas0111.github.io/crosscheck"


def rewrite_html(text: str, base: str, site_url: str) -> str:
    base = "/" + base.strip("/") if base.strip("/") else ""
    text = text.replace("{{BASE_URL}}", site_url)
    # Root-relative URLs inside attributes become base-prefixed.
    text = re.sub(r'(\b(?:href|src|poster)=")/(?!/)', rf'\1{base}/', text)
    text = re.sub(r'(data-replay=")/(?!/)', rf'\1{base}/', text)
    text = text.replace('content="{{BASE_URL}}', f'content="{site_url}')
    # Interactive routes become static Pages routes.
    text = re.sub(rf'href="{re.escape(base)}/console[^"]*"', f'href="{base}/demo/"', text)
    text = re.sub(rf'href="{re.escape(base)}/runs[^"]*"', f'href="{base}/demo/#runs"', text)
    text = re.sub(rf'href="{re.escape(base)}/verify[^"]*"', f'href="{base}/verify/"', text)
    text = re.sub(
        rf'href="{re.escape(base)}/guide/([a-z0-9-]+)([?#][^"]*)?"',
        lambda m: f'href="{base}/guide/{m.group(1)}/{m.group(2) or ""}"',
        text,
    )
    text = re.sub(rf'href="{re.escape(base)}/guide([?#][^"]*)?"',
                  lambda m: f'href="{base}/guide/{m.group(1) or ""}"', text)
    return text


def build(out: Path, base_path: str = "/crosscheck", site_url: str = DEFAULT_SITE) -> Path:
    web = ROOT / "web"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    base = "/" + base_path.strip("/") if base_path.strip("/") else ""

    def page(source: Path, dest: Path, base: str = base, site_url: str = site_url) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(rewrite_html(source.read_text(encoding="utf-8"), base, site_url))

    page(web / "index.html", out / "index.html")
    page(web / "demo.html", out / "demo" / "index.html")
    page(web / "console.html", out / "console.html")
    page(web / "runs.html", out / "runs.html")
    page(web / "verify.html", out / "verify.html")
    page(web / "verify-static.html", out / "verify" / "index.html")
    page(web / "404.html", out / "404.html")
    docs = web / "docs"
    if docs.is_dir():
        for source in sorted(docs.glob("*.html")):
            if source.name == "index.html":
                page(source, out / "guide" / "index.html")
            else:
                page(source, out / "guide" / source.stem / "index.html")
    shutil.copytree(web / "assets", out / "assets")
    (out / ".nojekyll").write_text("")
    sitemap = [f"{site_url.rstrip('/')}/"]
    for rel in ("demo/", "verify/", "guide/"):
        sitemap.append(f"{site_url.rstrip('/')}/{rel}")
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {site_url.rstrip('/')}/sitemap.xml\n"
    )
    urls = "".join(f"<url><loc>{url}</loc></url>" for url in sitemap)
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + "</urlset>"
    )
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="_site")
    parser.add_argument("--base-path", default="/crosscheck")
    parser.add_argument("--site-url", default=DEFAULT_SITE)
    args = parser.parse_args()
    out = build(Path(args.out), args.base_path, args.site_url)
    print(f"built {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
