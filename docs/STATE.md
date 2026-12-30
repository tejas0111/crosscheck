# State — Zyrelyx Global AI Hackathon

Last updated: **2026-12-30 16:59 UTC**. Deadline: **2026-12-31 15:15 UTC**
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
  - Latest verified implementation commit: `b5efead` (docs/counts on top of
    workspace `a63371c`, tolerance `0b5b148`, brief `4319e7a`, licenses `334ccb0`,
    external truth `523ca65`, docs/QA/competitors).
  - This STATE/PROGRESS ledger update is committed immediately after `b5efead`.
  - Full `bash scripts/verify.sh` **6/6 PASS** on `a63371c`; site/assets/page/deploy
    tests pass on `b5efead`.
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
| 7 | **Docs clarity / stale counts**: test count 1,042, sample 26/26, live 18/18, links, rebase conflicts | Demo 15% | `ses_d38212217ffex2RuMtpMD8nUTm` | **Merged** `b5efead`; 38 site/deploy tests pass |
| 8 | **Competitive landscape**: 6 comparators, strongest rival, fair advantage | Innovation 25% + Utility 25% | `ses_d38808b12ffeIxzFgYJ3bJ4rto` | **Merged** `459cc3b`; source URLs verified |
| 9 | **Submission package**: `SUBMISSION.md`, `RELEASE_CHECKLIST.md`, `DEVPOST_FORM.md`, `BUSINESS_CASE.md` | Demo 15% | `ses_d385b10d9ffev73eROEl7iv4PZ` | Refreshed with rules/AI/attribution; final count refresh after push pending |
| 10 | **Final release**: push, restart live, smoke test, fresh-clone verify, round-4 blind judges, final STATE/PROGRESS | All | orchestrator + Astra/freeai subagents | **In progress** |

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

## Blind judge scores (round 3, latest)

Weights: Architecture 35%, Innovation 25%, Utility/Scale 25%, Demo 15%.
Weighted values recomputed from the criterion scores (judge prose rounded differently).

| Judge | Architecture | Innovation | Utility/Scale | Demo | Weighted | Report |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 8 | 8 | 7.5 | **7.925** | `/data/workspace/crosscheck-private/panel-round-3/sponsor.md` |
| Veteran judge | 7 | 8 | 6 | 5 | **6.700** | `/data/workspace/crosscheck-private/panel-round-3/veteran.md` |
| Skeptical user | 7 | 6.5 | 5 | 5.5 | **6.150** | `/data/workspace/crosscheck-private/panel-round-3/skeptic.md` |
| **Mean** | **7.33** | **7.50** | **6.33** | **6.00** | **6.925** | |

Round-2 mean was **8.17** (range 7.65–8.75). The drop was driven mainly by one judge
reporting a transient live URL timeout (public URL rechecked 200; keepalive running),
plus the now-addressed external-truth/tolerance/workspace gaps. Round-4 judges run
after live restart + final push.

## Next action

Commit and push the merged tree + docs/ledger, restart the live service on latest
code (`a63371c`/`b5efead`), smoke-test live endpoints/replay/verify/report/bundle,
run fresh-clone verification, refresh submission counts, then spawn 3 new blind
judges (round 4) with only the public submission and official criteria. Fix any
concrete new defect; be honest about remaining structural limitations.

## User-only remaining steps

1. Upload `docs/demo/crosscheck-walkthrough.mp4` (2:06/2:07, 1920x1080, H.264/AAC +
   subtitles) to YouTube or Vimeo (Public or Unlisted).
2. Paste the video URL into Devpost and `submission/SUBMISSION.md`; replace pending marker.
3. Upload thumbnail/gallery images listed in `submission/DEVPOST_FORM.md`.
4. Confirm student status, age/territory eligibility, and roster (team up to 4,
   one submission per participant).
5. Review and click final **Submit** on Devpost before **2026-12-31 15:15 UTC**.
