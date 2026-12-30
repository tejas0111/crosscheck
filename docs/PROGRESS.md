# Progress log — Zyrelyx Global AI Hackathon

Working log of the submission cycles. Event source links and assumptions:
[`docs/brief.md`](brief.md). Deadline: **Dec 31, 2026, 15:15 UTC**.

## Current status (2026-12-30 20:24 UTC)

| Evidence | Result |
| --- | --- |
| Test suite | **1,281 collected**; final full `scripts/verify.sh` pending on local `8703429` (18 commits ahead of `origin/master` `e782d30`) |
| Last verified full run | **6/6 PASS** on `cdef9ff` (fuzz guardrails); `2df0cab` etc merged after |
| Semantic audit | 664 questions/676 runs; pre-fix 404 completed/260 escalated, 8 critical/high false certifications; post-fix independent re-audit 292 completed/372 escalated, **8,212 checks pass**, no wrong completed in corpus; guardrails `2df0cab` + `383ba97`; integrity gate `8d43b27` |
| Round-8 blind judges | Sponsor 7.75, Veteran 8.10 (weighted criteria; report printed 8.00), Skeptical 7.35; computed mean **7.73** |
| Documentation & visuals | Mermaid diagrams + rendered SVGs (`4e2274e`, `c66f73e`), 5 real-data SVG charts, README 141-line rewrite (`50abd56`, `92da18c`, `8703429`), metric definitions, threat model, semantic audit, quick demo, API/CLI refs, repo map/community files, Makefile; launch film v2 78.25s 1080p60 + captions; 12 refreshed screenshots |
| Live review service | PID `3885324` pre-wave; last QA 0 failures on `e782d30`: 4 datasets/3 metrics, 58 runs (56 completed/2 escalated), 56/56 stored receipts verify; final restart/QA pending after integrity+scope merge |
| Videos | Walkthrough 126.93s 1080p; launch film v2 78.25s 1080p60 H.264/AAC 18.3MB + 26 captions; hero 80.03s; short 66.67s; decode pass |
| Repository | Public repo + Pages green through `e782d30`; 18 local commits pending push after final verify; Apache-2.0 + third-party notices + font OFL files |

## Blind judge panel (round 8, latest)

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Rank view |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 9 | 6 | 8 | **7.75** | finalist contender |
| Veteran judge | 9 | 8 | 7 | 8 | **8.10** | finalist contender |
| Skeptical user | 8 | 8 | 6 | 7 | **7.35** | strong architecture, pilot for analyst review |
| **Mean** | **8.33** | **8.33** | **6.33** | **7.67** | **7.73** | |

Round-8 findings all fixed locally: scope-loss false certs (semicolon/comma periods,
`enterprise & all`, `enterprise and EMEA`, refund predicate) in `383ba97`; duplicate
refund `R-0069`/orphan `O-1257` snapshot integrity gate in `8d43b27`; independent
reproduction confirms escalations with zero receipts and clean March $27,983.67 / Q3
$97,653.58 controls. Previous rounds: round-7 mean 7.77, round-6 7.72, round-5 7.48,
round-4 7.85. Reports in `/data/workspace/crosscheck-private/panel-round-8/`.

## Cycle log (concise)

| Cycle | Changes | Evidence |
| --- | --- | --- |
| 1–11 | Protocol state machine/invariants, hash-chained events, SQL sandbox vs Python row-level recompute, adjudication/retry/escalation, signed re-runnable receipts, 5 metrics/2 packs, contracts, MCP/SDK, Docker/CI/benchmarks, online model path, bundles, runtime oracle, audit reports, console auto-verify, 994 tests | `docs/ARCHITECTURE.md`, test suite, `benchmark-latest.json`, `docs/MODEL_EVIDENCE.md` |
| 12–13 | Fresh-clone + mobile QA; external-oracle one-command demo (`scripts/oracle_demo.py`, labelled synthetic fixture; 27/27 checks) | `docs/checkpoint-11.md`, `tests/test_oracle_demo.py` |
| 14–15 | External-truth hardening (`external_truth` sealed/derived, tamper consistency, control-total true), docs clarity/QA, competitive landscape, rules brief, third-party notices + font OFL licenses | `tests/test_external_truth.py`, `docs/COMPETITORS.md`, `docs/brief.md`, `334ccb0` |
| 16–17 | Tolerance policy (abs 0.01 default + rel bps, fail-closed provenance/trust, bundle precision, resume), workspace isolation (DB/state namespacing, deterministic memory, URI fragment fix, CLI override), validation fix | `a63371c`, `0b5b148`, independent verifier PASS |
| 18–20 | Stale docs counts, QA sweep, competitor/rules docs, round-4 judges (8.10/8.10/7.35 mean 7.85), real March flagship attribution + AOV extraction transparency, observed online latency (`cc54246`), fuzz-audit 664-question corpus | `panel-round-4/`, `qa-round4.md`, `docs/MODEL_EVIDENCE.md` |
| 21–22 | Model-evidence coverage fix (25 top-level online = 23 completed + 2 escalated; exclude 9 offline +24 children), round-5 judges (mean 7.48), mixed-scope compound guardrail | `tests/test_model_evidence.py`, `21945c4` |
| 23–24 | Round-6 judges (mean 7.72); question semantics (NFKC/Unicode digits, cohort punctuation, one-sided dates, average/aggregation guards) | `33ff3c7`, `d1720f2`, `1,137` tests at that point |
| 25–26 | Round-7 judges (mean 7.77); adversarial fuzz audit found 8 false certs; fix `2df0cab`; independent re-audit PASS 292 completed/372 escalated, 8,212 checks; full verify 6/6 `cdef9ff`; live PID 3885324 | `semantic-fuzz-round8.md`, `panel-round-7/` |
| 27 | Parallel production sprint: snapshot integrity gate (`8d43b27`), scope-coverage fix (`383ba97`), website redesign + charts (`6cfc989`/`c0a226e`), Mermaid diagrams + SVG charts (`4e2274e`/`c66f73e`), README rewrite + links (`50abd56`/`92da18c`/`8703429`), metric definitions/threat model/semantic audit/quick demo/API+CLI refs/repo+dev tooling, launch film v2 (`104b370`), screenshot gallery (`7907f21`); local 18 commits ahead, 1,281 tests collected | 38 site/deploy tests, 64 diagram/integrity tests, browser checks 24 views, ffprobe/decode, 2.6MB screenshot manifest; final verify/push/live restart pending |

## Next targets

1. **Ship gate:** full `scripts/verify.sh` on `8703429`; push 18 commits; restart live on latest runtime; final live/Pages/browser QA + CI check; update submission counts/files to 1,281 tests + wave features.
2. **User-only:** upload video URL to YouTube/Vimeo Public/Unlisted (recommended walkthrough 2:07; optional launch film v2 78s), paste into Devpost, upload gallery, confirm eligibility/roster, click final Submit before deadline.
3. **Ongoing loop:** fix any new concrete high-impact defect; keep structural limitations explicit; no final submit/publish by assistant.
