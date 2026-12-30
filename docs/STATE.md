# State — Zyrelyx Global AI Hackathon

Last updated: **2026-12-30 19:56 UTC**. Deadline: **2026-12-31 15:15 UTC**
(~22.3 hours remaining). No `STOP` file present.

## Event and rules summary

- Event: Zyrelyx Global AI Hackathon — <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Rules/resources: <https://zyrelyx-global-ai-hackathon.devpost.com/rules> ·
  <https://zyrelyx-global-ai-hackathon.devpost.com/resources>
- Details and source links: [`docs/brief.md`](brief.md) (checked 2026-12-30).
- Judging weights (assumption: duplicate 25% typo resolved as 35/25/25/15 = 100%):
  - Technical Architecture & Engineering Depth — 35%
  - Innovation & Originality — 25%
  - Real-World Utility & Scalability — 25%
  - Execution & Demo Clarity — 15%
- Deliverables: working build/live deployment, public source repo, technical
  walkthrough video (YouTube/Vimeo Public/Unlisted, 2–4 min target), architecture
  and setup summary.
- Eligibility: students only, above age of majority, geographic exceptions; teams up
  to 4, one submission per participant. Entrant confirmed student status; age,
  territory and roster must be confirmed by user.
- Originality: core code, orchestration, prompts and creative assets must originate
  within Dec 1–31, 2026 (first commit Dec 22). Third-party components must be
  attributed in both repo and Devpost; `THIRD_PARTY_NOTICES.md` + font OFL files updated.
- Disqualifiers: plagiarism, pre-existing commercial product presented as new,
  fabricated benchmarks/metrics/results, tampering, harassment, incomplete entry.
  No confirmed existing disqualifier identified; high residual risk is the still-missing
  public video URL + final submission.
- Prizes per Devpost API: $14,375 advertised ($6,250 / $5,000 / $3,125), apparently
  infrastructure credits despite cash labels; exact allocation unverified.
- Sponsor tech: no mandatory sponsor SDK found; Adaption Labs credits are optional.
- AI-use: no explicit ban found; disclose conservative AI-assisted development and
  review in both repository and Devpost.

## Locked bet

Crosscheck is a verification protocol for AI data answers: a number is published
only after an independent second method re-derives it, method independence is
enforced by artifact type in a state machine, and an Ed25519-signed, re-runnable
receipt proves the correction. Differentiator: protocol-enforced cross-examination
plus externally re-verifiable receipts, not prompt voting or LLM-judge prose.

## Repository and live surfaces

- Public repo: <https://github.com/tejas0111/crosscheck> (`master`).
  - Latest pushed/verified commit: `cdef9ff` (fuzz-audit guardrails `2df0cab` + docs
  counts/ledger); full `bash scripts/verify.sh` **6/6 PASS**.
  - Test count **1,209 collected**; independent 664-question fuzz re-audit PASS
    (292 completed / 372 escalated, 8,212 checks pass; 7 unsupported cases escalate,
    mid-market verifies $413,120.13; controls verify).
  - Live restarted on latest code (`PID 3885324`), public health 200, `live_qa` 0 failures.
  - Includes workspace `a63371c`, tolerance `0b5b148`, brief `4319e7a`, licenses
    `334ccb0`, external truth `523ca65`, docs/QA/competitors, round-4 docs `dc8b151`,
    report favicon `0e7a8ca`, counts `9ced026`, lint `cda285f`, landing `066effa`.
  - `docs/MODEL_EVIDENCE.md`/evidence script correction is pending verification.
- Live console: <https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech>
  (temporary review sandbox; public health 200, keepalive `/data/tmp/keepalive.sh`;
  live service restart on latest code is pending).
- Static replay site: <https://tejas0111.github.io/crosscheck/> (Pages deploy for
  pushed commits succeeded; CI for `334ccb0` was in progress).
- Live data (older deployed build): 4 datasets, 3 declared metrics, 58 runs
  (56 completed / 2 escalated); all 56 stored receipts verify; report/bundle/
  refusal/docs endpoints 200.

## Backlog and status

| Rank | Item | Criterion | Owner | State |
| --- | --- | --- | --- | --- |
| 1 | **Workspace isolation**: DB/state namespacing, URI fragment safety, CLI override, tests | Architecture 35% + Utility 25% | `ses_d383097dcffeXgwha0dxu2Svrc` + Astra verifier `ses_d38330a03ffeHjWc6QOsAYoCuF` | **Verified PASS**; merged `6e2dd1c` + `fc92253` + `a63371c`; 36 workspace/tolerance tests; fragment repro verified |
| 2 | **External-truth assurance**: `external_truth` sealed/derived, tamper checks, all surfaces | Architecture 35% + Utility 25% | `ses_d388cdd63ffe1vnREXMkVSEVB1` + verifier | **Verified PASS**; merged `91f9803` + `523ca65` |
| 3 | **Tolerance policy**: absolute + relative bps, fail-closed provenance/trust, bundle precision, resume | Architecture 35% | `ses_d388cbe68ffeQyBJq0g2NBpx6S` + Astra verifier | **Verified PASS**; merged `0b5b148`; full suite 1,012 passed / 12 skipped, 19 tolerance tests |
| 4 | **Rules brief audit**: prizes, eligibility, disqualifiers, AI-use, prior work, judges | Execution 15% + eligibility | `ses_d38502ca5ffecPDJTDhIIYHDp3` | **Merged** `4319e7a`; no confirmed disqualifier |
| 5 | **Third-party attribution audit**: versions, OFL files, notices | Rules compliance | `ses_d384c1e55ffem2eCF7WHuOsVx1` | **Merged** `ad9c13c` as `334ccb0`; site tests pass |
| 6 | **QA sweep / docs fixes**: live/Pages/mobile/links/receipts/video/secret scan | Demo 15% + Utility 25% | QA + docs workers | **Verified PASS**; docs fixes merged; final live re-QA after restart pending |
| 7 | **Docs clarity / stale counts**: test count 1,209, sample 26/26, live 18/18, links, rebase conflicts | Demo 15% | `ses_d38212217ffex2RuMtpMD8nUTm` | **Merged**; counts updated after semantics regression tests; site/deploy tests pass |
| 8 | **Competitive landscape**: 6 comparators, strongest rival, fair advantage | Innovation 25% + Utility 25% | `ses_d38808b12ffeIxzFgYJ3bJ4rto` | **Merged** `459cc3b`; source URLs verified |
| 9 | **Submission package**: `SUBMISSION.md`, `RELEASE_CHECKLIST.md`, `DEVPOST_FORM.md`, `BUSINESS_CASE.md` | Demo 15% | `ses_d385b10d9ffev73eROEl7iv4PZ` | Refreshed with rules/AI/attribution; final count refresh after push pending |
| 10 | **Round-4 blind judges**: 3 new Astra judges on public repo/live after restart | All | sponsor `ses_d381adf3effetSMHY2Q8W7Sq7U`, veteran `ses_d381adf3dffeWz5B3yJtPsK2Nt`, skeptic `ses_d381adf3bffesdnyhLwrPe54UJ` | **Complete**: 8.10 / 8.10 / 7.35, mean **7.85**; reports in `panel-round-4/` |
| 11 | **Model-evidence coverage fix**: include receiptless escalations, exclude offline/child runs, accurate denominators | Utility 25% + sponsor flaw | `ses_d37eedff1ffeEcOwFU7gY9iBJW` | **Verified PASS**: live script 25 top-level online = 23 completed + 2 escalated; 23/23 receipts; 9 offline + 24 children excluded; merged `0c20ffc`; 8 tests; full verify 6/6 PASS |
| 12 | **Round-5 blind judges**: 3 new Astra judges after landing/evidence updates | All | sponsor `ses_d37e24bb9ffeIQCywrdX88BKxK`, veteran `ses_d37e24bb7ffeWY2YJpBN7wpTvl`, skeptic `ses_d37e24bb6ffeA2iXX4oscgm01D` | **Complete**: 7.40 / 7.55 (judge arithmetic typo 7.65) / 7.50; computed mean **7.48**; reports `panel-round-5/` |
| 13 | **Mixed-scope compound guardrail**: refuse mixed population/status/period compound questions before receipt; preserve shared scope | Architecture 35% + Utility 25% | `ses_d37dfeb1fffei5zFVTxrUtOv1H` | **Verified PASS**: `21945c4`; 16 scope tests; live/worker tests 1,051/12 skip pre-rebase; full verify 6/6 on merged tree |
| 14 | **Flagship attribution correction**: switch hero/docs to genuine March SQL join error; label AOV as extraction error | Demo 15% + honesty | `ses_d37ddc575ffeNnWOfDxF8Jy6Cd` | **Merged** `a969076`; 49 site/docs/evidence tests pass; live URLs 200 |
| 15 | **Observed online latency evidence**: recorded durations for 25 top-level online runs (parent/full parts) with caveats | Utility 25% + Demo | `ses_d37d139cfffeUqEWcCQ6kj4yjJ` | **Merged** `cc54246`; 23 completed median 69.518s/p95 255.138s incl parts; AOV 172.941s; March 83.750s |
| 16 | **Round-6 blind judges**: 3 new Astra judges on 8731096 | All | sponsor `ses_d37c75267ffev28Gks3yYSI6QT`, veteran `ses_d37c7525fffeM75qYg7x4nl4Qe`, skeptic `ses_d37c7525bffeF8r45mSLrHixVO` | **Complete**: 7.50 / 7.85 / 7.80, computed mean **7.72** (up from 7.48; reports `panel-round-6/`; sponsor found 3 semantics counterexamples) |
| 17 | **Question-semantics guardrails**: refuse customer-cohort questions, NFKC-normalize Unicode, implement one-sided date bounds | Architecture 35% + Utility 25% | `ses_d37c4d63cffeJbt1GKwlD3AIJE` | **Verified PASS**: cohort ESCALATED 0 receipt; full-width Q3 ２０２５ ESCALATED same as ASCII; from 2026-03-12 -> 516 verified; merged `33ff3c7`; full verify 6/6 on `51fcfaa`; 1,209 collected |
| 18 | **Round-7 blind judges**: 3 new Astra judges on 11759b1 | All | sponsor `ses_d37b1f132ffeE3mLiXw2kFSqOz`, veteran `ses_d37b1f130ffeQQVqkD5Xw2Jwjc`, skeptic `ses_d37b1f12effe3WDVBjQQQNuiSd` | **Complete**: 7.75 / 7.85 / 7.70 (computed; report printed 7.60); mean **7.77**; reports `panel-round-7/` |
| 19 | **Round-7 semantics fixes**: all Unicode decimal digits, cohort punctuation, average/aggregation denominator | Architecture 35% + Utility 25% | `ses_d37af9028ffesHYXZJb4BOdotG` | **Local reproduction verified**: Arabic-Indic/Devanagari Q3 ٢٠٢٥/२०२५ ESCALATED; cohort punctuation ESCALATED; average customer revenue/average net revenue ESCALATED; Q3 $97,653.58, AOV $1,775.52, Q3 2026 169, refunded Q3 18 verify; merged `d1720f2`; 1,209 collected; full verify pending |
| 20 | **Final release**: full verify/push `d1720f2`, restart live, final QA, submission/ledger refresh | All | orchestrator + QA | Pushed `d0ecf8f`; full verify 6/6 on `3b0bf9e`; live PID 3702891; QA PASS |
| 21 | **Adversarial semantic fuzz audit**: 664 questions/676 runs vs independent CSV evaluator | Architecture 35% + Utility 25% | `ses_d37954a9dfferkSK3bFC73X355` | Found 8 critical/high false certifications + variants; report `semantic-fuzz-round8.md` |
| 22 | **Fuzz guardrail fix**: reject unbound operators/predicates/cohorts/multi-period/unknown metric/segment; support mid-market + completed counts | Architecture 35% + Utility 25% | `ses_d378fb7efffeaTIMcTXavUOJm4` + fuzz auditor | **Verified PASS**: independent 664-question re-audit (292 completed/372 escalated, 8,212 checks pass, no wrong completed in corpus); 7 cases ESCALATE, mid-market $413,120.13, controls verify; merged `2df0cab`; full verify 6/6 on `cdef9ff` |
| 23 | **Final release**: full verify/push fuzz fix, live restart, QA, submission/ledger refresh | All | orchestrator + QA | **Pushed `cdef9ff`; full verify 6/6; live PID 3885324; live_qa 0 failures**; submission refresh pending |

## Decisions

- Keep the existing Crosscheck project and core protocol; do not pivot.
- Keep structural limits honest: synthetic demo data, no customer pilot, no
  Snowflake/BigQuery connector, temporary sandbox hosting, single workspace per
  API process (not enterprise RBAC), same-author method definition unless operator
  supplies oracle/control total.
- `same-snapshot` receipts must not be presented as external truth; oracle /
  control-total routes are the external-truth path.
- Default/legacy receipts verify under the 0.01 absolute tolerance even if env policy
  changes; custom tolerance requires explicit trusted policy or signature/event
  provenance.
- Workspace isolation is storage namespacing + optional token auth, not enterprise
  multi-tenant RBAC; seed/env inputs and process-global metric registry remain shared.
- Maintenance of `docs/STATE.md` and `docs/PROGRESS.md` is part of the release.
- Subagents use only `xingchiapi/gpt-6.3-astra` or `freeai/auto/coding:free`.
- Mandatory YouTube/Vimeo upload and final Devpost submit remain user-only; assistant
  never clicks final submit or publish.

## Blind judge scores (round 7, latest)

Weights: Architecture 35%, Innovation 25%, Utility/Scale 25%, Demo 15%.

| Judge | Architecture | Innovation | Utility/Scale | Demo | Weighted | Report |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 9 | 6 | 8 | **7.75** | `/data/workspace/crosscheck-private/panel-round-7/sponsor.md` |
| Veteran judge | 9 | 8 | 6 | 8 | **7.85** | `/data/workspace/crosscheck-private/panel-round-7/veteran.md` |
| Skeptical user | 9 | 8 | 6 | 7 | **7.70** | `/data/workspace/crosscheck-private/panel-round-7/skeptic.md` |
| **Mean** | **8.67** | **8.33** | **6.00** | **7.67** | **7.77** | |

Round-6 mean was **7.72**; round-5 7.48; round-4 7.85. Round 7 exposed further
false-certification edge cases, all fixed in `d1720f2` and independently reproduced:
Arabic-Indic/Devanagari year digits silently matched 2026 (now normalize/refuse);
punctuation variants of customer-cohort wording bypassed guard (now refused);
"average customer revenue"/"average net revenue" returned total (now refused unless
explicit AOV/operation); Q3 total $97,653.58, AOV $1,775.52, Q3 2026 169 and
refunded Q3 18 still verify. Remaining structural limits: explicit metric-definition
approval/independent ledger distinction, no real customer pilot, no Snowflake/BigQuery,
and only one top-level online adjudication/retry in retained runs.

## Next action

Refresh submission files to 1,209 tests + fuzz guardrails/round-7 results; run live/Pages
QA + CI check; optionally run round-8 judges on `cdef9ff` and fix only concrete
high-value defects until deadline or STOP file.

## User-only remaining steps

1. Upload `docs/demo/crosscheck-walkthrough.mp4` (2:06/2:07, 1920x1080, H.264/AAC +
   subtitles) to YouTube or Vimeo (Public or Unlisted).
2. Paste the video URL into Devpost and `submission/SUBMISSION.md`; replace pending marker.
3. Upload thumbnail/gallery images listed in `submission/DEVPOST_FORM.md`.
4. Confirm student status, age/territory eligibility, and roster (team up to 4,
   one submission per participant).
5. Review and click final **Submit** on Devpost before **2026-12-31 15:15 UTC**.
