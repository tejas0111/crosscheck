# State — Zyrelyx Global AI Hackathon

Last updated: **2026-12-30 16:05 UTC**. Deadline: **2026-12-31 15:15 UTC**
(~24.5 hours remaining). No `STOP` file present.

## Event and rules summary

- Event: Zyrelyx Global AI Hackathon — <https://zyrelyx-global-ai-hackathon.devpost.com/>
- Rules/resources: <https://zyrelyx-global-ai-hackathon.devpost.com/rules> ·
  <https://zyrelyx-global-ai-hackathon.devpost.com/resources>
- Details and source links: [`docs/brief.md`](brief.md).
- Judging weights (assumption: duplicate 25% typo resolved as 35/25/25/15 = 100%):
  - Technical Architecture & Engineering Depth — 35%
  - Innovation & Originality — 25%
  - Real-World Utility & Scalability — 25%
  - Execution & Demo Clarity — 15%
- Deliverables: working build/live deployment, public source repo, technical
  walkthrough video (YouTube/Vimeo Public/Unlisted, 2–4 min target), architecture
  and setup summary.
- Eligibility assumption: entrant is a student; overview says "Students only".
  No organizer confirmation received; logged in `docs/brief.md`.
- Not disqualified: no restricted sponsor SDK required; no fake users/metrics;
  no final submission or publish clicked by assistant.

## Locked bet

Crosscheck is a verification protocol for AI data answers: a number is published
only after an independent second method re-derives it, method independence is
enforced by artifact type in a state machine, and an Ed25519-signed, re-runnable
receipt proves the correction. Differentiator: protocol-enforced cross-examination
plus externally re-verifiable receipts, not prompt voting or LLM-judge prose.

## Repository and live surfaces

- Public repo: <https://github.com/tejas0111/crosscheck> (`master`, latest
  pushed commit `523ca65`; full `bash scripts/verify.sh` 6/6 PASS before push).
- Live console: <https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech>
  (temporary review sandbox; local health `200` and public health `200`
  rechecked 2026-12-30 14:42 UTC).
- Static replay site: <https://tejas0111.github.io/crosscheck/> (Pages deploy
  for `5aaa247` succeeded; `523ca65` deploy triggered by push).
- CI: GitHub Actions running for `523ca65`; prior `860022e`/`5aaa247` checks green.

## Backlog (ranked by weighted impact / effort)

| Rank | Item | Criterion served | Owner | State |
| --- | --- | --- | --- | --- |
| 1 | **Workspace/tenant scoping** for persisted runs, datasets, receipts and config, backward compatible, tested | Utility/Scale (25%) + Architecture (35%) | subagent `ses_d38871bfeffeZ16OIrAwmu0nFA` (clone `/data/tmp/subagent-workspace`) | independent verifier FAIL on edge cases (memory URI determinism, compact/file URI, CLI override); fixer addressing + rebasing |
| 2 | **External-truth assurance hardening**: make `same-snapshot` vs independent-source explicit in receipt/verify/console/report/docs | Architecture (35%) + Utility (25%) | subagent `ses_d38a03debffc9hVmDT85WHm4Zj` (clone `/data/tmp/subagent-oracle`) | independent verification PASS; rebased and merged as `91f9803` + `523ca65`; targeted 66 tests pass |
| 3 | **Tolerance policy**: relative + absolute tolerance, consistent in adjudication and receipt verification | Architecture (35%) | subagent `ses_d388cbe68ffeQyBJq0g2NBpx6S` (clone `/data/tmp/subagent-tolerance`) | verifier FAIL (provenance skip, env-change break, self-declared trust, precision); fixer addressing + running full tests |
| 4 | **Independent QA sweep**: live/Pages availability, mobile browser, links, sample receipt, video decode, secret scan | Demo (15%) + Utility (25%) | subagent `ses_d3889f5b0ffeKTI6V1tVZlO4IQ` | PASS on live/Pages/mobile/links/receipts/videos/secrets; docs defects fixed in `d3b8e27`, merged as `41a393b` |
| 5 | **Prominent model-gateway / free-tier / DuckDB-SQLite trade-off docs** and judge-facing demo clarity | Demo (15%) + Utility (25%) | subagent `ses_d3886e3b8ffe45D0H2P5jJJbLa` (clone `/data/tmp/subagent-docs`) | review-fixed `b9087d6`; merged as `e536b05` + `9ceb046` |
| 6 | **Competitive research**: dated `docs/COMPETITORS.md` with verified comparators, strongest rival, fair advantage, honest limits | Innovation (25%) + Utility (25%) | subagent `ses_d38808b12ffeIxzFgYJ3bJ4rto` (clone `/data/tmp/subagent-competitors`) | review-fixed `071bc88`; merged as `459cc3b` |
| 7 | **Submission package audit**: local `submission/SUBMISSION.md`, `RELEASE_CHECKLIST.md`, new `DEVPOST_FORM.md`, `BUSINESS_CASE.md`; user-only actions clear | Demo (15%) | subagent `ses_d385b10d9ffev73eROEl7iv4PZ` | complete; refresh after final merge/push |
| 8 | **Final integration, fresh-clone verify, live restart/smoke, re-judge round 4, STATE/PROGRESS update** | All | orchestrator + QA subagent | current `523ca65` pushed and `scripts/verify.sh` 6/6 PASS; integrations pending |

## Decisions

- Keep the existing Crosscheck project and core protocol; do not pivot.
- Keep structural limits honest: synthetic demo data, no customer pilot, no
  Snowflake/BigQuery connector, temporary sandbox hosting, same-author method
  definition unless operator supplies oracle/control total.
- `same-snapshot` receipts must not be presented as external truth; oracle /
  control-total routes are the external-truth path.
- Maintenance of `docs/STATE.md` and `docs/PROGRESS.md` is part of the release.
- The mandatory YouTube/Vimeo upload and final Devpost submit remain user-only;
  assistant never clicks final submit/publish.

## Blind judge scores (round 3, latest)

| Judge | Architecture 35% | Innovation 25% | Utility/Scale 25% | Demo 15% | Weighted | Report |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sponsor engineer | 8 | 8 | 8 | 7.5 | **7.90** | `/data/workspace/crosscheck-private/panel-round-3/sponsor.md` |
| Veteran judge | 7 | 8 | 6 | 5 | **6.80** | `/data/workspace/crosscheck-private/panel-round-3/veteran.md` |
| Skeptical user | 7 | 6.5 | 5 | 5.5 | **6.15** | `/data/workspace/crosscheck-private/panel-round-3/skeptic.md` |
| **Mean** | **7.33** | **7.50** | **6.33** | **6.00** | **6.95** | |

Round-2 mean was **8.17** (7.65–8.75). The drop is driven mainly by reported
live-demo timeout during one judge's session (public URL rechecked `200` at
14:42 UTC; keepalive `/data/tmp/keepalive.sh` running), plus the structural
flaws above. Next judge round after integration.

## Next action

Wait for workspace and external-truth subagents, verify their commits with
independent tests, cherry-pick/merge into `master`, then launch the tolerance
and docs slices in freed subagent slots. Update `docs/PROGRESS.md` and this
file after each merge.

## User-only remaining steps

1. Upload `docs/demo/crosscheck-walkthrough.mp4` (2:07) to YouTube or Vimeo
   (Public or Unlisted).
2. Paste the video URL into the Devpost submission form.
3. Click the final Devpost **Submit** button.
