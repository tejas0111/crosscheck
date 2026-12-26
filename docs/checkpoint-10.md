# Checkpoint 10 - cycle ~441 (26 Dec 2026, 21:00 UTC)

Deadline: **31 Dec 2026, 07:15 PST / 15:15 UTC**. No STOP file. Repository
`/data/workspace/zyrelyx-hackathon`, `master` at `78fd27f`; public repo
https://github.com/tejas0111/crosscheck; GitHub Pages
https://tejas0111.github.io/crosscheck/; live review sandbox
https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/ (own isolated DB/data under
`crosscheck-local/live-data`); handoff bundle `/data/workspace/crosscheck.bundle`.

## What changed since checkpoint 9

- **Real free-model path live:** OpenRouter's free quota was exhausted; the review
  service runs the free `cheaperinference/beam-contributor` model through a
  secret-safe OpenAI-compatible gateway helper. Live hero run `run_31960e12fefa`:
  4 model calls, artifact-bound claim `$97,653.58`, verifier recompute agrees, accepted
  attempt 1, `model_mode: online`, receipt verified.
- **Film re-cut minimally with real output:** 80.0 s hero / 66.7 s short cut (live
  badge `LIVE FREE MODEL - BEAM-CONTRIBUTOR - MODEL_MODE ONLINE`), new live hero card,
  real live-console/receipt/ledger/tamper frames, 126.9 s offline-policy walkthrough
  with `OFFLINE POLICY - NO MODEL KEY` badge synced to Pages. Narrated live beats via
  edge-tts; captions/transcripts/SRT/VTT regenerated.
- **Pages replay + interactive CTAs:** static replay uses the live run
  (`$97,653.58`, `online · beam-contributor`), full landing/demo/verify pages, and hero/
  scene/footer CTAs link directly to the live console/tamper lab. Disposable-sandbox
  notice appears in `/console` only when anonymous local mutations are enabled.
- **Receipt integrity (round 125):** Ed25519 signing enabled on the hosted service
  (private key outside repo, public key `config/receipt-public-key.pem`); existing
  workspace receipts counter-signed with body/hash unchanged; portable `/api/verify`
  requires signatures when hosted verification is configured; tamper/re-seal and
  stripped/re-lowered-attempts forgeries fail `signature`; `provenance_checked` flags
  portable scope. Sample **25/25**, live hero **17/17 portable / 20 stored**, tampered
  +$1 → **23/25** and **15/17** (`signature` + `answer`).
- **Self-serve metric contracts + CSV upload (round 126):** `GET/POST
  /api/metrics/contracts`, console **Define a metric**, validation/persistence/reload,
  mutation gate, prompt catalog now carries declared metric SQL semantics
  (`sql_example`) so online models keep the declared aggregation. Live run
  `run_03cdbb459692` (uploaded `live-deals-demo`, `live_deals`): 2 deals, online,
  attempt 1, verify 20/20. A numeric-`qty` probe with a COUNT contract accepted attempt
  1 (2 widgets, online, 20/20) then was removed to keep the live workspace curated.
- **Self-serve control totals (round 126):** `GET/POST /api/reconciliation/totals`,
  console **Set control total**, persisted runtime precedence, exact source-aware
  escalation reasons (synthetic fixture vs operator label), and **sealed
  `reconciliation_expected`** on accepted receipts. Only the sealed total is
  re-checked by `reconciliation.external`; later config edits cannot validate or
  invalidate old receipts. Live: wrong `3.00` → `run_88abc47cda50` escalated with
  `source: operator control total (live self-serve demo)`; correct `2.00` →
  `run_eb0cbd327631` completed, 21/21 stored, 18/18 portable.
- **Ops/truth fixes:** live service isolated from local repo DB (the cause of stale
  failing receipts after local `verify.sh`); curated live history **21 runs, 19/19
  stored receipts verify, 0 fail, 2 escalated without receipt**; replay now loads the
  run's own dataset; `docs/REPRODUCE.md`, `SUBMISSION.md`, README counts synced;
  residual "certified" reconciliation wording removed; landing receipt block labelled
  as the offline-policy 2-attempt sample.
- **Cross-process event append hardening:** 300 retry attempts with capped jittered
  backoff; DuckDB cache build lock + thread-unique temp file fixes a fresh-checkout
  race that had hung concurrent first runs; mutation catalogue pattern updated.

## Verification evidence

- Local `bash scripts/verify.sh`: **ALL CHECKS PASSED (6/6)** on `78fd27f` (lint, mypy,
  pytest **950 tests**, protocol run, independent oracle fixture, MCP server).
- `python scripts/mutate.py --check`: **133/133** apply and compile.
- `python scripts/audit_submission.py`: **34/34** refs resolve, 0 placeholders.
- GitHub Actions `78fd27f`: test (3.11) success, test (3.12) success, Docker success;
  mutation shards are long-running at checkpoint time.
- Live QA: `/api/health` online `cheaperinference/beam-contributor`, 4 datasets;
  21 runs, 19 receipts all verify, 2 escalated without receipt; sample 25/25; hero
  17/17 portable & 20 stored; `run_eb0cbd327631` 18 portable / 21 stored with sealed
  control total 2.0; `/runs`, `/console`, `/verify` 390/1280 clean; replay for
  `run_eb0cbd327631` shows `live-deals-demo · deals 3 · verifies live_deals`.
- Pages `78fd27f` deployed; hero CTA/live links present; film content-length 4,265,130.

## Scores / judging

- Round 124 (on live-model pre-signing build): sponsor 7.1, veteran 6.8, skeptic 7.10.
- Round 125 (signing + synthetic ledger): sponsor 7.35, veteran 6.95, skeptic 6.15 —
  exposed unsigned receipt forging, out-of-date counts, unbadged Pages walkthrough.
- Round 126 (self-serve metrics + control totals): sponsor 7.2, veteran 6.95, skeptic
  7.35 — confirmed self-serve live workflow; exposed stale oracle receipts, runtime
  label borrow, anonymous sandbox, stale counts.
- Round 127 (after DB cleanup/banner): sponsor 6.6, veteran 6.95, skeptic **7.9** —
  confirmed clean workflow/tamper resistance; remaining top flaws are user-only video
  host and ephemeral host plus items addressed immediately afterward (online contract
  SQL semantics, sealed-only reconciliation checks, replay dataset, fallback policy).
- Ranking estimates across rounds: ~75th-95th percentile of ~1,300, typically top
  5-15%; strongest competitors are durable vertical finance/reconciliation agents with
  real connectors/pilots and compliant hosted media.

## Open risks / remaining weaknesses

1. **User-only mandatory video host:** upload `docs/demo/crosscheck-demo.mp4` (80.0 s)
   to YouTube/Vimeo Public/Unlisted; paste URL into Devpost Video URL field and
   `submission/SUBMISSION.md`. Self-hosted MP4 violates compiled rules.
2. **User-only durable hosting:** review sandbox is temporary and its anonymous
   mutations are labelled; `docker compose up --build` is ready for a durable host.
3. **User-only final submit:** never auto-clicked; human review required.
4. **Structural limits (disclosed):** same-author methods, five built-ins + declared
   contracts, bounded contract DSL, internal same-snapshot default (`oracle_configured:
   false`), no ERP/GL connector, single-workspace SQLite store, temporary sandbox,
   free-model latency/reliability (review box now uses labelled `online-fallback` on
   failure; durable default stays fail-closed).
5. **Unsigned local receipts:** default local quickstart receipts are checksum-sealed
   only; correction-history/dispute provenance needs hosted signing, `--db`, or a key.
   Disclosed in README Known limitations.

## Next targets before deadline

- Confirm the long GitHub mutation shards finish green (do not push over the run).
- Consider CLI provenance advisory for unsigned local receipts; optional UI polish for
  self-serve contract/control forms (raw filter JSON friction).
- Keep live workspace curated and DB isolated; final QA right before deadline.
- Keep all user-only handoff items clearly marked blocked, not silently claimed done.
