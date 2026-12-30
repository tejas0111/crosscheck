# Crosscheck Screenshot Gallery

Captured 2026-12-30 in Chromium. Each image shows one viewport at 1× scale.

The [capture manifest](screenshot-manifest.json) records each page URL, scroll position, timestamp and repository-relative PNG path.

| Screen | Desktop | Mobile |
| --- | --- | --- |
| Landing page · March dispute | [1440×900](landing-hero.png) | [390×844](mobile-landing.png) |
| Landing page · benchmarks | [1440×900](landing-benchmarks.png) | [390×844](mobile-benchmarks.png) |
| Console | [1440×900](console-live.png) | [390×844](console-live-mobile.png) |
| Tamper lab | [1440×900](verify-lab.png) | [390×844](verify-lab-mobile.png) |
| March report | [1440×900](march-report.png) | — |
| Static verifier | [1440×900](verify-static.png) | — |
| Recorded March demo | [1440×900](demo-html.png) | — |
| Runs | [1440×900](runs-html.png) | — |

The live service ran at `http://127.0.0.1:8000`. The static verifier and recorded demo came from `web/`, served from the repository root with `python3 -m http.server 18762 --bind 127.0.0.1 --directory web`.
