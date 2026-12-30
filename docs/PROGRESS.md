# Progress log — Zyrelyx Global AI Hackathon

Working log of the submission cycles. Event source links and assumptions:
[`docs/brief.md`](brief.md). Deadline: **Dec 31, 2026, 15:15 UTC**.

## Current status

| Evidence | Result |
| --- | --- |
| Test suite | **1,209 collected**; full `scripts/verify.sh` **6/6 PASS** on `3b0bf9e`; fuzz guardrail fix merged `2df0cab` (worker full suite 1,197 passed / 12 skipped); final full verify pending |
| CI / Pages | GitHub Actions Pages deploy success for pushed commits; CI for `334ccb0` in progress; final push/CI check pending |
| Live review service | 4 datasets, 3 declared metrics, 58 runs (56 completed / 2 escalated), **56/56 stored receipts verify**, `report`/`bundle`/`refusal`/`docs` endpoints 200 (older deployed build; restart pending) |
| Online model evidence | 44 receipts (43 `online`, 1 labelled `online-fallback`), **44/44** bundle re-verifications |
| Receipt checks (current verifier) | Signed sample **26/26** (tampered 24/26); live `run_31960e12fefa` **18/18** (tampered 16/18); disputed `run_f937de1c17e2` **26/26** |
| Link checks | QA sweep: live 43/43 links/assets 200, Pages 29/29 200; docs relative links verified |
| Mobile/browser check | 390×844 + 1440×900 Chromium checks: 20/20 views, 0 JS/network errors, 0 broken images, no horizontal overflow |
| Videos | Walkthrough 126.93 s / 1920×1080 / H.264+AAC + subtitles; hero 80.03 s; short 66.67 s; all 5 MP4s full-decode exit 0 |
| Security/secrets | 320 tracked files scanned: no real credentials; third-party notices + font OFL files added (`334ccb0`) |
| Fresh clone | Previous public baseline verified; final fresh-clone run pending after last push |

## Blind judge panel (round 7, latest)

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Rank view |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 9 | 6 | 8 | **7.75** | finalist contender |
| Veteran judge | 9 | 8 | 6 | 8 | **7.85** | architecture shortlist |
| Skeptical user | 9 | 8 | 6 | 7 | **7.70** | strong architecture, pilot for analyst review |
| **Mean** | **8.67** | **8.33** | **6.00** | **7.67** | **7.77** | |

Round-6 mean 7.72; round-5 7.48. Round-7 found: Arabic-Indic/Devanagari digits
`٢٠٢٥`/`२०२५` silently verified as 2026; punctuation cohort `customers (with …)`/
`customers—with …` verified 63 instead of escalating; `average customer revenue…`
verified total $97,653.58 instead of $2,271.01/customer or clarification. All fixed
in `d1720f2` (independent reproduction confirms escalation/no receipts for bad cases,
Q3 total/AOV/Q3 2026/refunded controls verify). Remaining: metric-definition approval
and independent-ledger distinction, more online adjudications, online latency/cost
still limitations. Reports: `panel-round-7/`.

## Blind judge panel (round 6, prior)

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Rank view |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 8 | 6 | 8 | **7.50** | upper quartile |
| Veteran judge | 9 | 8 | 6 | 8 | **7.85** | finalist/architecture contender |
| Skeptical user | 8.5 | 8 | 6.5 | 8 | **7.80** | strong finalist, not unattended finance |
| **Mean** | **8.50** | **8.00** | **6.17** | **8.00** | **7.72** | |

Round-5 mean 7.48; round-4 7.85. Sponsor found three semantics counterexamples
(customer cohort→order filter; full-width Unicode year; open date narrowed to single
day), fixed in `33ff3c7` with independent reproduction; veteran reproduced March
$19,201 correction with 26/26 checks; skeptical still asks for explicit metric-
definition approval and clearer separation from independent ledger truth. Reports:
`panel-round-6/`.

## Blind judge panel (round 5, prior)

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Rank view |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 7 | 9 | 6 | 8 | **7.40** | top 15–20% |
| Veteran judge | 9 | 8 | 6 | 6 | **7.55** | Systems Architect shortlist |
| Skeptical user | 8 | 8 | 6 | 8 | **7.50** | strong finalist, not production-ready finance |
| **Mean** | **8.00** | **8.33** | **6.00** | **7.33** | **7.48** | |

Round-4 mean was 7.85. Round-5 surfaced two concrete correctness/credibility gaps:
mixed-scope compound questions published wrong answers (fixed fail-closed in
`21945c4`: mixed scope ESCALATED with 0 attempts/receipts; shared scope verified) and
the AOV hero misattributed a Crosscheck extraction error to the model (fixed in
`a969076`: flagship now genuine March SQL INNER JOIN error $8,782.67→$27,983.67,
missing $19,201; AOV labelled extraction error). Remaining asks: explicit metric-
definition approval before publication, independent ledger distinction, more online
adjudications, online latency benchmarks. Reports: `panel-round-5/`.

## Blind judge panel (round 4, prior)

Three new blind reviewers scored the post-workspace/tolerance public submission:

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Rank view |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 9 | 8 | 7 | 8 | **8.10** | top 5–10% |
| Veteran judge | 9 | 8 | 7 | 8 | **8.10** | top 10% |
| Skeptical user | 8 | 8 | 6 | 7 | **7.35** | top 15% |
| **Mean** | **8.67** | **8.00** | **6.67** | **7.67** | **7.85** | |

Round-3 mean was 6.925. Flaws named: same-author business-definition risk (booked
revenue includes cancelled/refunded; docs now show completed-only $89,558.33),
bundles contain raw rows (privacy warning added), online evidence excluded
receiptless escalations (fix in progress), quickstart/demo focused on first-pass
success (README now points to real AOV recovery `run_f937de1c17e2`), walkthrough
overstates replay (verify vs `--db` boundaries documented). Reports:
`/data/workspace/crosscheck-private/panel-round-4/`.

## Blind judge panel (round 3, prior)

Three new blind reviewers (sponsor engineer, veteran judge, skeptical user) scored only
the submitted repo, live URL and official criteria. Weighted by 35/25/25/15:

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Rank view |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 8 | 8 | 7.5 | **7.925** | top 15–20% |
| Veteran judge | 7 | 8 | 6 | 5 | **6.700** | mid-pack (reported transient live timeout) |
| Skeptical user | 7 | 6.5 | 5 | 5.5 | **6.150** | ~50th percentile |
| **Mean** | **7.33** | **7.50** | **6.33** | **6.00** | **6.925** | |

Recurring flaws named: same-author method definitions without operator oracle/control
total, default `same-snapshot` assurance (now explicit via `external_truth`), single
SQLite workspace (now storage-namespaced, not enterprise RBAC), no Snowflake/BigQuery,
synthetic-only data/no customer pilot, and the user-only YouTube/Vimeo upload.

## Blind judge panel (round 2, prior)

| Judge | Architecture | Innovation | Utility/Scale | Demo | Weighted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sponsor engineer | 9 | 9 | 8 | 9 | **8.75** |
| Veteran judge | 9 | 8 | 7 | 8 | **8.10** |
| Skeptical product judge | 8 | 7 | 7 | 9 | **7.65** |
| **Mean** | 8.67 | 8.00 | 7.33 | 8.67 | **8.17** |

## Cycle log (concise)

| Cycle | Changes | Evidence |
| --- | --- | --- |
| 1–3 | Protocol state machine + invariants, hash-chained event log, read-only SQL sandbox vs independent Python recompute, adjudicator/retry/escalation, signed re-runnable receipts, CLI/API/console | `tests/test_protocol.py`, `test_e2e.py`, `test_verifier.py`; `docs/ARCHITECTURE.md` |
| 4–6 | Five built-in metrics across warehouse + SaaS packs, declared metric contracts, group/ranking/comparison/trend, MCP server + Python SDK, Docker/CI/benchmarks | `tests/test_metric_contract*.py`, `test_mcp.py`, `test_client.py`, `docs/BENCHMARK.md` |
| 7–9 | Online free-model path and model derivation, signed refusal records, self-contained verification bundles, runtime operator oracle, self-serve uploads/contracts/control totals | `docs/MODEL_EVIDENCE.md` (44/44 bundles), `test_refusal_record.py`, `test_runtime_oracle.py` |
| 10 | Hardened derivation: ambiguous challenge-copy retry; finite/required numeric uploads; race-free snapshot staging; DuckDB/PostgreSQL numeric-ID remap; judge pack + FAQ; 985 tests | `test_challenge_coincidence.py`, `test_warehouse.py`, `test_snapshots.py`; 133/133 mutation catalogue |
| 11 | Self-hosted CSP-safe `/api/docs`; bounded multipart reads; console auto-verify + replay identity fix; audit reports; SSE `no-store`; `/demo` route; refreshed screenshot; 994 tests | `web/assets/api-docs.*`, `bundle.py`, `cli.py`, `client.py`, tests + headless Chromium checks |
| 12 | Verification sweep: fresh clone + full verify 6/6 (fixed `.[dev,signing]` docs), mobile CDP on live/Pages, ffmpeg decode all films, same-origin link crawls, PROGRESS + checkpoint 11 | `docs/checkpoint-11.md` |
| 13 | External-oracle one-command demo: `python scripts/oracle_demo.py` runs `require_oracle=True`, seals `assurance: independent-source` + `oracle_sha256`, re-verifies 27/27 checks; labelled synthetic fixture | `scripts/oracle_demo.py`, `tests/test_oracle_demo.py`, `docs/SCENARIOS.md` scene 4 |
| 14 | External-truth hardening: sealed/derived `external_truth` field with tamper-evidence, control-total/oracle semantics, API/CLI/console/report/SDK/MCP surfaces; docs clarity & QA fixes; competitive landscape; rules brief | `tests/test_external_truth.py`; merged `91f9803`/`523ca65`, `e536b05`/`9ceb046`, `459cc3b`, `4319e7a` |
| 15 | Third-party attribution + font OFL files; `THIRD_PARTY_NOTICES.md` dependency categories | merged `334ccb0` |
| 16 | Configurable absolute + relative tolerance policy (`CROSSCHECK_ABS_TOLERANCE`, `CROSSCHECK_REL_TOLERANCE_BPS`), fail-closed provenance/trust, bundle precision, resume; 19 tolerance tests | `src/crosscheck/tolerance.py`, `tests/test_tolerance.py`; merged `0b5b148`; full suite 1,012 passed / 12 skipped |
| 17 | Workspace isolation: DB/state namespacing, deterministic memory URIs, URI fragment/query scoping, CLI override/reset, benchmark flag, validation; fragment leak fixed + validation duplicate fix | `tests/test_workspace_isolation.py`; merged `6e2dd1c` + `fc92253` + `a63371c`; 36 workspace+tolerance tests, independent Astra PASS |
| 18 | Stale-doc refresh: 1,041 test count, 26/26 sample, 18/18 live, badge anchors, workspace/tolerance docs, historical count qualifiers | merged `b5efead`; 38 site/deploy tests pass; full `scripts/verify.sh` 6/6 on `a63371c` |
| 19 | Round-4 judge-fix docs + QA polish: flagship real recovery run `run_f937de1c17e2`; replay boundary, revenue definition, bundle privacy, evidence coverage 25 top-level; static verifier counts; report inline favicon + regression test (1,042 tests) | merged `dc8b151` + `0e7a8ca`; site tests pass; `tests/test_bundle_report.py` 3 pass |
| 20 | Round-4 blind judges + QA + lint/push: 8.10/8.10/7.35 mean 7.85; QA full 1,029 pass/12 skip, live 58 runs/56 receipts verify; lint E501 favicon fix; pushed cda285f; landing recovery copy `066effa`; round-4 ledger `24c8df4` | `panel-round-4/`, `qa-round4.md`; full `scripts/verify.sh` 6/6 on `cda285f`; 38 site tests pass on `066effa` |
| 21 | Model-evidence coverage fix: derive mode independently of receipt; include 25 top-level online runs (23 completed + 2 escalated with 4 model.called each, no receipt), exclude 9 offline-policy + 24 children; 23/23 receipts re-verified; 8 focused tests; 1,047 collected | `scripts/model_evidence.py`, `tests/test_model_evidence.py`, `docs/MODEL_EVIDENCE.md`; merged `0c20ffc`; live script check confirmed summary 25/23/2/23 |
| 22 | Round-5 adversarial fixes: mixed-scope compound guardrail (intent `shared_metric_filters`; 16 tests; mixed scope ESCALATED 0 receipt; shared scope reverified) `21945c4`; flagship corrected to genuine March model SQL join error and AOV extraction error labelled `a969076`; 1,063 tests collected; full verify 6/6 `e10e6c4` | `src/crosscheck/intent.py`, `agents/planner.py`, `tests/test_e2e.py`, web/docs copy; targeted scope/site tests pass |
| 23 | Observed online latency evidence added: 23 completed median 69.518s / p95 255.138s incl multipart; all 25 median 56.000s; AOV 172.941s; March child 83.750s; full trend 655.946s; caveats vs offline 42.1 runs/s | `docs/MODEL_EVIDENCE.md`, `docs/BENCHMARK.md`; commit `cc54246`; 41 doc/model tests pass |
| 24 | Question-semantics guardrails: customer-cohort refusal, NFKC Unicode normalization, one-sided date bounds; sponsor counterexamples fixed; 16 semantics/CLI tests; full suite 1,076 passed/12 skipped; final full verify 6/6 `51fcfaa`; pushed; live restarted PID 3643114 live_qa 0 failures | `src/crosscheck/intent.py`, `cli.py`, tests; merged `33ff3c7` |
| 25 | Round-7 Unicode/cohort/average guardrails: normalize all Nd decimal digits; punctuation-robust cohort guard (1,031 separator variants tested); fail-closed aggregation/denominator guard; independent repro confirms 6 bad cases ESCALATE and 4 controls verify; 1,209 collected; full verify 6/6 `3b0bf9e`; pushed; live PID 3702891 live_qa 0 failures | `src/crosscheck/intent.py`, `tests/test_e2e.py`, docs; merged `d1720f2`; `3b0bf9e` |

## Next targets

1. **Final release checks:** commit/push `2df0cab` + counts/ledger after full verify, restart live, smoke/QA, submission refresh to 1,209 tests.
2. **Fuzz follow-up:** receive independent 664-question re-audit; continue adversarial testing/round-8 judges and low-risk fixes until deadline/STOP.
3. **User-only publication:** upload `docs/demo/crosscheck-walkthrough.mp4` (2:07) to
   YouTube/Vimeo Public or Unlisted, paste URL into Devpost and `submission/SUBMISSION.md`,
   then click final Submit. Never auto-submitted.
4. **Structural limits disclosed:** same-author definitions (operator oracle/control total available), storage-level workspace namespacing not enterprise RBAC, no Snowflake/BigQuery connector, synthetic data/no customer pilot, temporary sandbox hosting.
