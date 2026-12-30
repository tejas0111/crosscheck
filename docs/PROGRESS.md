# Progress log — Zyrelyx Global AI Hackathon

Working log of the submission cycles. Event source links and assumptions:
[`docs/brief.md`](brief.md). Deadline: **Dec 31, 2026, 15:15 UTC**.

## Current status

| Evidence | Result |
| --- | --- |
| Test suite | **994 collected**; full `bash scripts/verify.sh` **6/6 PASS** (lint, mypy, pytest, protocol run, oracle fixture, MCP) |
| CI | Python 3.11 ✅, Python 3.12 ✅, Docker smoke ✅ (GitHub Actions) |
| Live review service | 4 datasets, 3 declared metrics, 58 runs (56 completed / 2 escalated), **56/56 stored receipts verify**, `report`/`bundle`/`refusal`/`docs` endpoints 200 |
| Online model evidence | 44 receipts (43 `online`, 1 labelled `online-fallback`), **44/44** bundle re-verifications |
| Link checks | live same-origin crawl 22 links / 0 broken; Pages 20 links / 0 broken |
| Mobile/browser check | 390×844 Chromium CDP pass on 10 live/Pages pages: no horizontal overflow, no JS/network errors; console replay auto-verified (`RECEIPT VERIFIED`) |
| Videos | Walkthrough 126.9 s / 1920×1080 / H.264+AAC+subtitle tracks; hero 80.0 s; decode exit 0, zero ffmpeg errors |
| Fresh clone | Latest public commit cloned; README quickstart (`.[dev,signing]`) install → CLI run `RECEIPT VERIFIED` → `crosscheck report` pass; full fresh-clone `scripts/verify.sh` **6/6 PASS** |

## Blind judge panel (round 2)

Three new blind reviewers (sponsor engineer, veteran judge, skeptical product judge) scored only
the submitted repo, live URL and official criteria:

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Rank view |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 9 | 9 | 8 | 9 | **8.75** | top 2–5% overall; top 1% engineering depth |
| Veteran judge | 9 | 8 | 7 | 8 | **8.10** | top quartile |
| Skeptical product judge | 8 | 7 | 7 | 9 | **7.65** | 80–85th percentile |
| **Mean** | 8.67 | 8.00 | 7.33 | 8.67 | **8.17** | |

Recurring flaws named: same-author method definitions (needs operator oracle/control total
for external truth), single SQLite workspace / no multi-tenant isolation, no Snowflake/BigQuery
connector, synthetic-only data (no customer pilot), and the user-only YouTube/Vimeo upload.

## Cycle log (concise)

| Cycle | Changes | Evidence |
| --- | --- | --- |
| 1–3 | Protocol state machine + invariants, hash-chained event log, read-only SQL sandbox vs independent Python recompute, adjudicator/retry/escalation, signed re-runnable receipts, CLI/API/console | `tests/test_protocol.py`, `test_e2e.py`, `test_verifier.py`; `docs/ARCHITECTURE.md` |
| 4–6 | Five built-in metrics across warehouse + SaaS packs, declared metric contracts, group/ranking/comparison/trend, MCP server + Python SDK, Docker/CI/benchmarks | `tests/test_metric_contract*.py`, `test_mcp.py`, `test_client.py`, `docs/BENCHMARK.md` |
| 7–9 | Online free-model path and model derivation, signed refusal records, self-contained verification bundles, runtime operator oracle, self-serve uploads/contracts/control totals | `docs/MODEL_EVIDENCE.md` (44/44 bundles), `test_refusal_record.py`, `test_runtime_oracle.py` |
| 10 | Hardened derivation: ambiguous challenge-copy retry; finite/required numeric uploads; race-free snapshot staging; numeric-ID challenge remapping for DuckDB/PostgreSQL; public judge pack + FAQ; 985 tests | `test_challenge_coincidence.py`, `test_warehouse.py`, `test_snapshots.py`, `test_duckdb_backend.py`; 133/133 mutation catalogue applies |
| 11 | Self-hosted CSP-safe `/api/docs`; bounded multipart reads; console auto-verifies issued receipts + replay identity fix; audit reports in bundle/API/CLI/SDK/console/runs; SSE `no-store`; event brief; `/demo` backend route; refreshed hero screenshot; 994 tests | `web/assets/api-docs.*`, `bundle.py`, `cli.py`, `client.py`, `test_bundle_report.py`, `test_cli_report.py`, headless Chromium DOM/mobile checks |
| 12 | Verification sweep: fresh-clone quickstart + full `scripts/verify.sh` 6/6 (caught and fixed missing `signing` extra in JUDGE_PACK/REPRODUCE install commands), mobile CDP checks on live/Pages, ffprobe/ffmpeg decode on all films, same-origin link crawls, this public progress log + checkpoint | `docs/checkpoint-11.md`, command outputs above |
| 13 | Stronger external-oracle path: one-command `python scripts/oracle_demo.py` runs `require_oracle=True`, seals `assurance: independent-source` + `oracle_sha256`, and re-verifies (`27/27` checks); clearly labelled synthetic plumbing fixture; docs/JUDGE_PACK/SCENARIOS updated; 994 tests | `scripts/oracle_demo.py`, `tests/test_oracle_demo.py`, `docs/SCENARIOS.md` scene 4 |

## Next targets

1. **User-only publication:** upload `docs/demo/crosscheck-walkthrough.mp4` (2:07) to
   YouTube/Vimeo Public or Unlisted, paste URL into Devpost and `submission/SUBMISSION.md`,
   then submit. Never auto-submitted.
2. **External truth defaults:** document/encourage operator oracle or control-total binding
   in production deployments; keep the synthetic fixture clearly labelled.
3. **Scale/enterprise roadmap:** workspace isolation and warehouse connectors remain
   explicitly listed limitations; no unverified claims.
