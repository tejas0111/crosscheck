# State — Zyrelyx Global AI Hackathon

Last updated: **2026-12-30 20:24 UTC**. Deadline: **2026-12-31 15:15 UTC**
(~18.8 hours remaining). No `STOP` file present.

## Event and rules summary

- Event: Zyrelyx Global AI Hackathon — <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Rules/resources: <https://zyrelyx-global-ai-hackathon.devpost.com/rules> ·
  <https://zyrelyx-global-ai-hackathon.devpost.com/resources>
- Details and source links: [`docs/brief.md`](brief.md) (checked 2026-12-30).
- Criteria weights (assumption: duplicate 25% typo resolved): Architecture 35%,
  Innovation 25%, Utility/Scalability 25%, Execution/Demo 15%.
- Deliverables: working live build, public source repo, technical walkthrough video
  (YouTube/Vimeo Public/Unlisted, 2–4 min target), architecture/setup summary.
- Eligibility: students only, age of majority, geographic exceptions; teams up to 4,
  one submission per participant. Entrant confirmed student status; age/territory/roster
  are user confirmations.
- Originality window: Dec 1–31, 2026 (first commit Dec 22); third-party components must
  be attributed in repo + Devpost; documented in `THIRD_PARTY_NOTICES.md` + font OFL files.
- Disqualifiers: plagiarism, pre-existing commercial product as new, fabricated results/
  metrics, tampering, harassment, incomplete submission. No confirmed disqualifier.
  **High residual risk: video not uploaded + final Devpost submit not clicked.**
- Prizes per Devpost API: $14,375 advertised ($6,250 / $5,000 / $3,125; infrastructure
  credits vs cash label ambiguous). No mandatory sponsor SDK found. AI-assisted coding
  not explicitly prohibited; conservative disclosure included in submission copy.

## Locked bet

Crosscheck publishes a data answer only after an independent second method re-derives it,
enforces method independence by artifact kind in a state machine, and ships an Ed25519-
signed, re-runnable receipt proving the correction. Differentiator: protocol-enforced
cross-examination + portable evidence, not prompt voting or LLM-judge prose.

## Repository and live surfaces

- Public repo: <https://github.com/tejas0111/crosscheck> (`master`).
  - **Local HEAD `8703429` — 18 commits ahead of `origin/master` (`e782d30`)**; pending
    final full verify + push. Includes all wave merges below.
  - Test suite: **1,281 collected** (final full `scripts/verify.sh` pending on this tree).
- Live console: <https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech> (temporary sandbox;
  currently PID `3885324` from pre-wave runtime; **restart on integrity/scope fixes pending**).
  Recorded live data: 4 datasets, 3 metrics, 58 runs (56 completed / 2 escalated), 56/56
  stored receipts verified at last check.
- Static replay: <https://tejas0111.github.io/crosscheck/> (latest pushed Pages deploy green).
- Final verification/QA/CI status is refreshed after the pending push.

## Wave deliverables already merged locally (all cloned/verified from `e782d30`)

| Area | Commit(s) on local master | Evidence |
| --- | --- | --- |
| Snapshot integrity gate (duplicate keys, orphans) | `8d43b27` | duplicate `R-0069` / orphan `O-1257` independently reproduced as ESCALATED zero receipts; clean March $27,983.67 + Q3 $97,653.58 verify |
| Scope-coverage guard (semicolon/comma repeated periods, `enterprise & all`, `enterprise and EMEA`, refund predicate) | `383ba97` | all ambiguous cases ESCALATE zero receipts; working suite 1,251 passed / 12 skipped; controls verify |
| Fuzz guardrails (7 unsupported patterns escalate; mid-market correct) | `2df0cab` | independent 664-question re-audit: 292 completed / 372 escalated, 8,212 checks pass, no remaining wrong completed in corpus |
| Website redesign + real-data charts | `6cfc989` + `c0a226e` | dark editorial hero, March story, benchmark/latency charts, 38 tests, 9 browser views zero errors; 1,281 count |
| Mermaid diagrams + SVG charts | `4e2274e` + `c66f73e` | 5 rendered Mermaid SVGs (system/protocol/receipt/workspace/evidence) + 5 real-data charts, clipping/accessibility checks, integrity gate in diagrams |
| README + docs hub | `50abd56` + `92da18c` + `8703429` | 141-line front door, Quick Demo/metrics/threat/audit/API/CLI/diagrams/community links, launch film + screenshots linked |
| Metric definitions, threat model, semantic audit, quick demo | `13c2caa`, `4913817`, `43e3053`, `22cac9f` | code-backed formulas/guarantees; STRIDE; 664-question audit evidence; 30-second judge paths |
| API + CLI references, repo/community files, dev tooling | `4b57300`, `336ec08`, `70ef3ed` | 23 endpoints, 15 subcommands, CONTRIBUTING/COC/SUPPORT/CITATION/templates/repo map, Makefile+dependabot |
| Launch film v2 + screenshots | `104b370`, `7907f21` | 78.25s 1080p60 H.264/AAC launch film + 26 captions + notes; 12 refreshed screenshots (desktop/mobile/March report) |
| Prior core fixes | `a63371c`, `0b5b148`, `523ca65`, `4319e7a`, `334ccb0` | workspace isolation + URI fix, tolerance policy, external_truth, rules brief, third-party licenses |

## Decisions and limits

- Keep core protocol; no pivot. Structural limits disclosed: synthetic data/no customer
  pilot; no Snowflake/BigQuery; temporary sandbox hosting; storage-level workspace
  namespacing not enterprise RBAC; same-author definitions unless operator supplies
  oracle/control total; parser grammar-based with conservative refusals; rounding tie
  policy documented; bundles contain raw snapshot rows (controlled sharing only).
- `same-snapshot` receipts are not external truth; `external_truth` is explicit; oracle/
  control totals are external-truth paths.
- Default/legacy receipts verify under 0.01 absolute tolerance even when env policy
  changes; custom tolerance needs explicit trusted policy or authenticated provenance.
- Subagents use only `xingchiapi/gpt-6.3-astra` or `freeai/auto/coding:free`.
- Mandatory video upload + final Devpost submit are **user-only**; assistant never clicks
  final submit/publish.

## Blind judge scores (round 8, latest)

Weights 35/25/25/15. Recomputed from criterion scores:

| Judge | Architecture | Innovation | Utility/Scale | Demo | Weighted | Report |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 9 | 6 | 8 | **7.75** | `/data/workspace/crosscheck-private/panel-round-8/sponsor.md` |
| Veteran judge | 9 | 8 | 7 | 8 | **8.10** | `/data/workspace/crosscheck-private/panel-round-8/veteran.md` |
| Skeptical user | 8 | 8 | 6 | 7 | **7.35** | `/data/workspace/crosscheck-private/panel-round-8/skeptic.md` |
| **Mean** | **8.33** | **8.33** | **6.33** | **7.67** | **7.73** | |

Round-7 mean 7.77; round-6 7.72; round-5 7.48; round-4 7.85. Round-8 surfaced three
real defects, now fixed locally: scope-loss false certs (`383ba97`), duplicate refund/
orphan snapshot integrity (`8d43b27`), and earlier fuzz/round-7 guardrails (`2df0cab`).
Remaining judge asks: explicit metric-definition approval/independent ledger distinction,
more genuine online adjudications, online latency/cost evidence (recorded latencies now
documented; offline throughput vs online caveat explicit), walkthrough nuance.

## Next action

Run final full `scripts/verify.sh` on `8703429`; fix any failures; push all 18 commits;
restart live service on latest runtime (integrity + scope guards); run final live/Pages/
browser QA and CI/Pages check; sync final test/receipt counts and submission files; then
continue adversarial/low-risk improvements until deadline or STOP.

## User-only remaining steps

1. Upload `docs/demo/crosscheck-walkthrough.mp4` (2:07) to YouTube or Vimeo Public/Unlisted
   (new optional 78s launch film at `docs/demo/crosscheck-launch-v2.mp4` also available).
2. Paste video URL into Devpost and replace pending marker in `submission/SUBMISSION.md`.
3. Upload thumbnail/gallery images from `docs/screenshots/` + submission list.
4. Confirm student/age/territory eligibility and roster.
5. Review and click final **Submit** before **2026-12-31 15:15 UTC**.
