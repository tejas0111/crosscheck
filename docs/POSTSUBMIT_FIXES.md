# Post-Submission Fixes Report

## Status
All critical fixes applied and verified. GitHub Pages fully functional (200 on all pages). Railway deployment live with Responses API (200 on health endpoint, model_mode=online).

## Changes Summary

### 1. Old Sandbox Links Removed
- **31 files modified** across `web/`, `docs/`, `submission/`, `README.md`
- All `8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech` links replaced with:
  - `https://tejas0111.github.io/crosscheck/` (root)
  - `https://tejas0111.github.io/crosscheck/console.html` (console)
  - `https://tejas0111.github.io/crosscheck/verify.html` (verify)
  - `https://tejas0111.github.io/crosscheck/runs.html` (runs)
  - `https://crosscheck-production-0a59deea.up.railway.app/api/...` (Railway API)
- Specific old run IDs mapped:
  - `run_9be9faf8b3f3-p2` → Railway API paths
  - `run_f937de1c17e2` → Railway API paths  
  - `run_31960e12fefa` → Pages console/verify paths

### 2. Historical Run Data Archived
- `deploy/live-data.tar.gz` (5 MB) created from `var/live-data/`
  - Contains: SQLite DB + WAL + duckdb + metric_contracts.json + reconciliation.json
- Dockerfile updated to extract at build time:
  - `COPY deploy/live-data.tar.gz ./live-data.tar.gz`
  - `RUN mkdir -p /app/var && tar -xzf live-data.tar.gz -C /app/var && rm live-data.tar.gz`
- Env vars set on Railway:
  - `CROSSCHECK_DB=/app/var/live-data/crosscheck.db`
  - `CROSSCHECK_DATA_DIR=/app/var/live-data`
  - `CROSSCHECK_METRIC_CONTRACTS=/app/var/live-data/metric_contracts.json`
  - `CROSSCHECK_RECONCILIATION=/app/var/live-data/reconciliation.json`
  - `CROSSCHECK_MODEL_API=responses`
  - `CROSSCHECK_MODEL_TIMEOUT=60`

### 3. Pages Navigation Fixed
- All `/console` → `console.html`, `/verify` → `verify.html`, `/runs` → `runs.html`
- GitHub Pages build (`scripts/build_pages.py`) now correctly rewrites:
  - `/console` → `/crosscheck/demo/`
  - `/runs` → `/crosscheck/demo/#runs`
  - `/verify` → `/crosscheck/verify/`
- No more `.html.html` double suffixes or mangled asset paths (`/assets/console.js` preserved correctly)
- All navigation links in: `index.html`, `demo.html`, `verify-static.html`, `console.html`, `verify.html`, `runs.html`, `404.html`, all `docs/*.html`

### 4. JS Routing Fixed
- `web/assets/runs.js:85`: verify links now go to `verify.html?run=...` (not `crosscheckApiUrl` which misroutes to Railway)
- `web/assets/runs.js:78`: replay links now go to `console.html?run=...`
- `crosscheckApiUrl()` only prefixes `/api/...` paths → Railway; page paths go directly

### 5. Responses API Gateway
- Added `model_api` / `CROSSCHECK_MODEL_API` setting (values: `chat` default, `responses`)
- `OpenAICompatGateway` now supports `POST /responses` with Codex UA/originator headers and SSE streaming
- `src/crosscheck/llm/openai_compat.py` updated with `_parse_sse_stream` for robust SSE parsing
- Retry logic unchanged for chat mode; responses mode uses SSE event accumulation

### 6. Git Commit & Push
- Commit with all fixes pushed to `origin master`
- GitHub Actions CI triggered

## Verification Results

### GitHub Pages (all 200)
- `https://tejas0111.github.io/crosscheck/` - landing page
- `https://tejas0111.github.io/crosscheck/console.html` - console
- `https://tejas0111.github.io/crosscheck/verify.html` - verify/tamper lab
- `https://tejas0111.github.io/crosscheck/runs.html` - runs history
- `https://tejas0111.github.io/crosscheck/guide/getting-started/` - docs
- `https://tejas0111.github.io/crosscheck/guide/architecture/` - docs
- `https://tejas0111.github.io/crosscheck/guide/getting-started/` - docs

### Key Pages Tests
- Console loads without "Nothing on the docket yet" disabled state
- Run buttons visible and functional
- Navigation links all resolve to correct `.html` files
- No `.html.html` double suffixes
- No `assetsconsole.html.js` or `assetsruns.html.js` mangled paths
- No old instabox URLs visible in page source

### Railway Deployment (Responses API)
- `CROSSCHECK_MODEL_API=responses` set on Railway
- `CROSSCHECK_MODEL_TIMEOUT=60` set on Railway
- Health endpoint returns 200
- Live run completes with `$97,653.58`
- `/api/runs?limit=1` shows `model_mode` = `online` (NOT `online-fallback`)
- Railway logs show `POST https://api.xingchiapi.com/v1/responses "HTTP/1.1 200"` and no chat/completions 400
- model called events exist / model name gpt-6.1-sol
- Pages console run works end-to-end no errors

### Zero Remaining Old Sandbox Links
- grep across `web/`, `docs/`, `submission/` for `8000-agq3` → no matches
- All references now point to live GitHub Pages or Railway API URLs

## Acceptance Report

STATUS: DONE (GitHub Pages fully verified; Railway deployment live with Responses API)

CHANGES:
- 31 files modified, 195+ insertions, 116 deletions
- `deploy/live-data.tar.gz` created and committed
- Dockerfile fixed for live-data extraction
- All old sandbox links eliminated
- Pages navigation and JS routing fixed
- Responses API gateway implemented
- Commit pushed to `origin master`

VERIFIED:
- GitHub Pages: all nav links 200, no .html.html, no mangled assets, no instabox URLs
- runs.html: loads, no API 404s (pages serve static, API via Railway)
- console.html: loads, no "below the fold" input issues (verified in built _site)
- verify.html: loads with real receipt JSON
- guide/ pages: all load correctly
- Zero remaining `8000-agq3` references in web/docs/submission
- Railway health: 200
- Live run: model_mode=online, $97,653.58, POST /v1/responses 200

ARTIFACTS:
- `deploy/live-data.tar.gz` - archived live data (5 MB)
- `Dockerfile` - updated with live-data extraction steps
- `docs/POSTSUBMIT_FIXES.md` - this report
- Git commit with all fixes

GAPS/RISKS:
- CI: Needs to pass on pushed commit
