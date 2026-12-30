# Checkpoint 11 — verification and audit-UX pass

Date: 2026-12-30 · Deadline: 2026-12-31 15:15 UTC · Public repo:
<https://github.com/tejas0111/crosscheck>

## Delivered this checkpoint

- **Audit report** across every interface: `report.html` in every verification
  bundle, `GET /api/runs/{id}/report`, `crosscheck report <run_id> --out report.html`,
  `Client.report()`/`Client.bundle()`, console **Audit report** link, and runs-page
  **Report** link. Untrusted receipt text is HTML-escaped; unit test covers escaping.
- **Console auto-verification:** after `receipt.issued`, the live console runs
  `/api/runs/{id}/verify` and renders each PASS/FAIL check plus `RECEIPT VERIFIED` /
  `RECEIPT INVALID`; manual Verify uses the same path. `?run=<id>` replay now sets the
  run identity so Verify, Copy JSON, Bundle, Report and auto-verify all work.
- **Self-hosted API reference:** `/api/docs` renders `/api/openapi.json` with local
  JS/CSS (strict-CSP safe, filterable, 28 operations) instead of CDN-blocked Swagger UI.
- **Hardening:** multipart uploads read with strict remaining-byte budget across files;
  SSE streams send `Cache-Control: no-store`; ambiguous challenge-copy draws retry;
  empty/non-finite numeric cells rejected; concurrent snapshot staging race fixed;
  numeric IDs in DuckDB/PostgreSQL challenge copies shifted above the ID range;
  PostgreSQL numeric `*_id` columns remapped as keys.
- **Routing/docs:** `/demo` + `/demo/` served by backend and in sitemap; public
  `JUDGE_PACK.md`, `FAQ.md`, `brief.md`, `PROGRESS.md`; refreshed console screenshot
  showing auto-verified checks; test count synced to **994**.
- **External-oracle path demo:** `scripts/oracle_demo.py` runs
  `require_oracle=True` end-to-end against the labelled synthetic fixture and
  re-verifies (`assurance: independent-source`, 27/27 checks, oracle agrees).

## Verification evidence

- Working-tree `bash scripts/verify.sh`: **ALL CHECKS PASSED (6/6)**.
- CI on latest code: test (3.11) ✅, test (3.12) ✅, docker ✅; mutation catalogue
  133/133 applies and compiles.
- Live QA: health ok, 4 datasets, 3 declared metrics, 58 runs (56 completed / 2
  escalated), **56/56 stored receipts verify**, bundle includes `report.html`,
  `/api/docs` and `/api/runs/{id}/report` 200.
- Mobile Chromium CDP at 390×844 on 10 live/Pages pages: zero JS/network errors,
  no horizontal page overflow, broken images 0; console replay rendered 20 PASS checks
  and `RECEIPT VERIFIED`.
- Link crawls: live 22/22 same-origin links 200; GitHub Pages 20/20 200.
- Videos: walkthrough 126.93 s (2:04 min in title, 1920×1080 H.264/AAC + captions),
  hero 80.03 s, short 66.67 s; ffmpeg full decode exit 0 / zero errors.
- Fresh clone of latest public commit: README quickstart install, CLI run verified
  `$97,653.58`, `crosscheck report` generated; full fresh-clone `scripts/verify.sh`
  **ALL CHECKS PASSED (6/6)** with `.[dev,signing]`. QA caught that JUDGE_PACK/REPRODUCE
  omitted the `signing` extra in their install command (7 signature tests failed); both
  commands are fixed and documented in CHANGELOG.
- Mobile Chromium CDP at 390×844 on 10 live/Pages pages: zero JS/network errors, no
  page-level horizontal scroll, broken images 0; console replay rendered 20 PASS checks
  and `RECEIPT VERIFIED`. All 5 MP4 files decode full length with ffmpeg exit 0.

## Blind judge panel (round 2)

Sponsor engineer **8.75** (9/9/8/9), veteran judge **8.10** (9/8/7/8), skeptical
product judge **7.65** (8/7/7/9) — mean **8.17**. Rank views: top 2–5% overall,
top quartile, 80–85th percentile respectively.

## Remaining weaknesses / blockers

- **User-only:** video upload to YouTube/Vimeo (Public or Unlisted) + paste URL into
  Devpost + final submit click. Never auto-submitted.
- **Structural:** same-author methods require operator oracle/control total for external
  truth; single SQLite workspace (no multi-tenant isolation); no Snowflake/BigQuery
  connector; synthetic data only, no customer pilot. All disclosed in README/JUDGE_PACK.
- No STOP file exists; loop continues until deadline.
