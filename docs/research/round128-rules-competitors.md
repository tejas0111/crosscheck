# Round 128 research memo — Crosscheck (Zyrelyx Global AI Hackathon)
Prepared 2026-12-26. Read-only research; no repo files modified, nothing submitted.

**Access method note:** Devpost returns Cloudflare 403 to plain fetchers and r.jina.ai. All live
Devpost pages below were rendered on 2026-12-26 with headless Chromium (real browser, JS
challenge passed), timezone UTC. `/challenges/start_a_submission` and `/details/judging` still
hit the Cloudflare challenge → marked **unverified**.

---

## 1. Official hackathon recheck (live, 2026-12-26)

Sources: `https://zyrelyx-global-ai-hackathon.devpost.com/` (`/rules`, `/details/dates`,
`/resources`, `/updates`, `/project-gallery`, `/forum_topics`, `devpost.com/api/hackathons?search=zyrelyx`).

### Dates (verified, `/details/dates`, timezone UTC)
| Period | Begins | Ends |
|---|---|---|
| Submissions | Dec 01, 2026 5:00am UTC | **Dec 31, 2026 3:15pm UTC** |
| Judging | Jan 01, 2027 3:30am UTC | Jan 08, 2027 11:30am UTC |
| Winners | — | Jan 09, 2027 3:30am UTC |

Overview header prints: "Deadline: Dec 31, 2026 @ 3:15pm UTC" (viewer timezone; equals 7:15am PST /
10:15am EST / 8:45pm IST). Consistent with the earlier brief. "5 more days to deadline" shown.

### Judging criteria & weights (verified, unchanged)
Overview still lists:
- **Technical Architecture & Engineering Depth (35%)** — "production-grade engineering rather than thin API wrappers."
- **Innovation & Originality (25%)** — "differentiation from existing market tools."
- **Real-World Utility & Scalability (25%)** — duplicated verbatim a second time on the page (still sums to 125% as rendered; assume 25% once).
- **Execution & Demo Clarity (15%)** — "quality of the live deployment and technical walkthrough video."
Wording matches the Dec 22 brief; no weight/text change observed.

### Eligibility (CHANGED / NOW CONFIRMED — top risk)
Overview "Who can participate" now explicitly reads:
> "Above legal age of majority in country of residence
> Students only
> Companies/professional organizations excluded from participation
> All countries/territories, excluding standard exceptions"

So the Dec 22 "students only is only a forum claim" ambiguity is resolved on the live page:
**the overview states students only, companies/professional organizations excluded.** The
`/rules` page still does not mention student status. Both forum threads asking for clarification
(topic 46262 "Eligibility question: independent builder, not a student", 7 days ago; topic 46318
"Eligibility check: Nigeria resident, solo student, prize payout, multi-submit?", 3 days ago)
show **0 comments** — no organizer reply. Third-party listing entr.win also reports "Students only".

### Rule updates since Dec 22/26
- `/updates` contains exactly one post, timestamped "23 days ago" (~Dec 3):
  > "Final call for submissions — There are only 3 days left to complete your submission for Zyrelyx Global AI Hackathon."
  (Devpost boilerplate; no rule/date change.) **No new updates as of Dec 26.**
- `/rules` text unchanged from brief: build window ending Dec 31, 2026; up to 4 members, one entry
  per participant; IP retained + non-exclusive showcase license; plagiarism / pre-existing
  commercial products / fabricated benchmarks or demo results / tampering → immediate
  disqualification; async judging Jan 1–8; "missing required links, repositories, or media after
  the deadline may be disqualified."
- No required SDK/sponsor tech; prizes unchanged ($7k / $5k / $3k + Adaption Labs credits).

### Other live changes
- **Participants: 1501** (overview nav + `devpost.com/api/hackathons` `registrations_count: 1501`; was ~1237–1250 in earlier snapshots).
- **New judge listed: Amit Kala, "Creator of Lighthouse Labs (AgentLighthouse and access-control)"** alongside Carmen Ragg, Sai Santhosh, Kobi Tioro. Panel now 3 product/business + 1 agent-infra builder.
- Project gallery not yet public: "The hackathon managers haven't published this gallery yet, but hang tight!" → competitor projects not visible.
- Themes: Machine Learning/AI, Open Ended, Web. Prize pool $15,000.

### Required video host (verified, `/resources`) — COMPLIANCE GAP
> "Confirm your YouTube/Vimeo video is **Public** or **Unlisted** (not Private) and stays within the **2–4 minute** target."
Also "Confirm your GitHub/GitLab repo is public (not private) and includes a working README.md",
"Test your live link in an incognito/private browser window", contact `zyrelyx@gmail.com`.
Required deliverables (overview, "Requirements"): Working Build & Live Deployment; Source
Code / Repository Access; Technical Walkthrough Video; Architecture & Setup Summary.
- **Crosscheck currently has no YouTube or Vimeo URL anywhere in the repo** (grep only found an
  unrelated research link). Demo assets are GitHub/Pages-hosted MP4s: 80.0s hero
  (`docs/demo/crosscheck-demo.mp4`, 4.27 MB served on Pages) and 2:07 walkthrough
  (`docs/demo/crosscheck-walkthrough.mp4`, 5.08 MB). The 2:07 walkthrough fits the 2–4 min target;
  the 80s cut does not. Uploading the 2:07 walkthrough (and optionally the 80s cut as a second
  video) to YouTube/Vimeo as Public/Unlisted is the single highest-value compliance fix.

### Submission form fields — **UNVERIFIED**
`/challenges/start_a_submission` is behind Cloudflare/login and could not be read. Standard
Devpost submission fields (project name, elevator pitch, thumbnail, "About the project" text,
built-with tags, repo/website/video links) are inferred from Devpost's platform, not confirmed
from this challenge's form. The four required deliverables above are confirmed.

---

## 2. Competitor / adjacent-product survey (verification & audit receipts for AI analytics)

Six current examples, all publicly documented in 2026.

### A. veriSQL — open-source audit-grade gateway for AI-generated SQL (Jun 2026, MIT)
https://github.com/Sneha21032004/veriSQL (3 stars, 12 commits at check)
- **Does well:** 12 deterministic pre-execution checks (AST, schema, cartesian join, NULL semantics,
  date coverage, PII, invariants), AST auto-repair, hash-chained tamper-evident JSONL audit log,
  cross-dialect migration equivalence (structural + result-hash diff), dbt CI gate, MCP-ready
  tool shapes, zero LLM tokens for ~90% of checks, benchmarks published (83.3% recall / 90.9%
  precision on its corpus).
- **Lacks:** verifies the **query** against rules/ASTs; never executes an independent second method
  to re-derive the **number**. Audit log is an append-only event log, not a per-answer receipt
  that re-executes accepted *and rejected* derivations against a pinned dataset hash. No
  adjudicator, no targeted-critique retry loop, no disagreement gate.
- **Cheap feature / positioning for Crosscheck:** add a deterministic pre-flight SQL lint gate in
  front of the analyst (detect join-before-aggregate / fan-out patterns statically) so the
  protocol catches the classic bug before spending model tokens — AND sharpen the public
  comparison line: *"veriSQL checks the query before it runs; Crosscheck re-derives the answer
  and seals the wrong attempt, so anyone can re-run both."* (positioning = zero spend).

### B. DataCharter "Verifiable answer provenance" — signed offline-verifiable receipts (2026, Apache-2.0)
https://datacharter.dev/provenance.html · https://github.com/datacharter/datacharter
- **Does well:** Ed25519-signed portable receipts binding answer hash to exact governed SQL,
  relations, masked columns, result SHA-256, governance-surface hash, policy version, model, and
  audit chain head. Ships a **zero-dependency stdlib-only standalone verifier**
  (`tools/verify_receipt.py`) and documents the verification algorithm in 5 steps. Explicit
  "what this never contains": no raw rows/PII, only hashes.
- **Lacks:** the receipt proves *what the agent saw/was returned*, not that the answer is
  correct. Verifier checks signature + hashes, never re-executes a second derivation. No second
  method, no adjudication, no refusal. Its own docs call out the trust boundary: signed receipts
  prove integrity, not truth.
- **Cheap feature / positioning for Crosscheck:** ship the same primitive DataCharter got right —
  a **single-file, zero-install receipt verifier** (public key + receipt.json in, PASS/FAIL out;
  stdlib canonical JSON + SHA-256, SQLite re-execution of SQL + rows, pure-Python or `openssl`
  Ed25519) so a judge can verify without `pip install`. Also sharpen contrast: *"A provenance
  receipt proves what an agent read. A Crosscheck receipt proves the number survived an
  independent method — and still fails you if the dataset changed."*

### C. Bernstein — open-source governance layer, standard audit receipts + query receipts (2026)
https://docs.bernstein.run/en/latest/security/audit-receipt · https://docs.bernstein.run/en/latest/operations/datasources
- **Does well:** exports audit-chain ranges as **COSE_Sign1 / DSSE + in-toto Statement v1 /
  RFC 6962 transparency** receipts, verifiable by off-the-shelf tooling without installing
  Bernstein; deterministic byte-identical output; **query receipts** bind a canonicalized SELECT
  result SHA-256 into a signed lineage entry, with offline verify and `--re-execute` drift
  detection. Threat model is explicit (tampered chain, forged sig, swapped key).
- **Lacks:** governance/lineage scope — receipt attests what the agent was allowed to see and
  what bytes it read; no notion of a metric being independently re-derived, no adjudicator, no
  "publish nothing on disagreement", no analytics metric contracts.
- **Cheap feature / positioning for Crosscheck:** add a **DSSE/in-toto envelope export** (wrap
  the existing Ed25519-sealed receipt body as an in-toto Statement v1 subject digest) — JSON
  wrapper + reuse of the existing signing key, no new deps/credentials — so auditors can validate
  Crosscheck receipts with standard DSSE tooling. Positions Crosscheck alongside the emerging
  agent-receipt standards (in-toto agent-action predicate, IETF `draft-chueayen-attestation-receipts-03`,
  Sep 2026) instead of as a bespoke format.

### D. Nominal — agentic accounting reconciliation platform (2026, commercial)
https://nominal.so/ · https://nominal.so/agents/bank-reconciliation-agents
- **Does well:** deterministic + AI matching agents for bank/GL/intercompany reconciliation;
  exception-first workflow (only true mismatches surfaced); confidence-scored matching;
  resolution agents draft correcting entries; "full audit trail for every action"; human
  approval gates at each step. Strong finance-buyer narrative and "always-on" positioning.
- **Lacks:** closed-source ERP/bank-reconciliation vertical, not a callable verification layer
  for arbitrary analytics agents or text-to-SQL; the audit trail logs agent actions rather than
  giving an external party a re-runnable proof that a published KPI was independently re-derived;
  no portable, offline-verifiable answer receipt.
- **Cheap feature / positioning for Crosscheck:** borrow their **exception-first vocabulary** for
  the finance pitch: "every AI-reported metric is matched against a control total or it does not
  ship" — already backed by the existing self-serve control totals + reconciliation code. A
  small concrete add: emit a sealed **refusal record** on control-total escalation so finance can
  show auditors *what was blocked and why* (currently the run just escalates/publishes nothing).

### E. AuditWeave — tamper-evident evidence ledger for AI/data workflows (arXiv 2607.09682, Jun 2026, Apache-2.0)
https://arxiv.org/html/2607.09682 · https://pypi.org/project/auditweave/
- **Does well:** zero-dependency Python library; single hash-chained append-only ledger spanning
  RAG and tabular transformations with a 6-type event vocabulary (Source, Retrieval,
  Transformation, Inference, Decision, Attestation); reviewer-oriented navigation ("given a
  conclusion, return ordered evidence"); measured overhead (~22–39 µs/event), 100% detection
  across 2,000 tamper trials.
- **Lacks (explicitly, in its own paper):** "It does not verify the correctness or truthfulness
  of captured information"; tamper-*evident*, not tamper-resistant; no independent re-derivation,
  no publication gate, no adjudication, no answer-level receipt for numbers.
- **Cheap feature / positioning for Crosscheck:** quote their limitation as the category gap in
  the README/submission: *"Evidence ledgers (e.g. AuditWeave) record what the agent did and
  explicitly do not verify correctness. Crosscheck is the missing correctness gate: an answer is
  published only if a second, different method re-derives it, and verification re-executes the
  derivation."* Zero implementation cost, directly answers the "Innovation & Originality —
  differentiation from existing market tools" criterion (25%).

### F. Datafold Data Diff — cross-database value-level reconciliation (commercial, current)
https://www.datafold.com/data-diff · https://docs.datafold.com/faq/data-reconciliation
- **Does well:** compares two datasets at row/column/value level across any SQL sources;
  integrated into CI (PR comments) and agentic workflows via API and MCP; scheduled monitors;
  catches shifted joins and silent schema/value drift that aggregate tests miss.
- **Lacks:** reconciles **data against data** (source vs target, prod vs staging), not two
  *derivation methods for one answer*. No claim-level protocol, no per-question receipt, no
  adjudicator ruling on artifacts, no "disagree → publish nothing" rule, no audit narrative for
  a board-level number.
- **Cheap feature / positioning for Crosscheck:** *"Datafold diffs tables after a pipeline
  change; Crosscheck diffs two independent derivations before an answer is published."*
  Optional cheap feature: a `crosscheck diff <datasetA> <datasetB>` receipt variant that reuses
  the existing hash/verify machinery to produce a re-runnable table-diff receipt — no new
  dependencies.

### Other adjacent signals (no full review)
- `verified-analytics-agent` (Jul 2026): semantic-layer guardrail that makes unapproved metric
  queries unreachable + append-only audit trail; still no second-method re-derivation
  (https://github.com/ahwrist/verified-analytics-agent).
- `queryproof` (Go): AST falsification probes + signed `proof.json` integrity passport.
- `attestql` (Sep 2026): replays text-to-SQL benchmark golds/predictions with typed evidence.
- SQLMesh audits / dbt tests / Great Expectations: pipeline data-quality assertions, not
  per-answer verification.
- **Takeaway:** the market has many *receipt/audit-trail* tools and many *SQL lint* tools, but
  nearly all verify integrity (what was read/run) or query structure — almost none gate
  publication on a **second, different method** reproducing the number with a re-runnable
  receipt containing the rejected attempt. That remains Crosscheck's defensible wedge; state it
  explicitly.

---

## 3. Public GitHub repo presentation check (2026-12-26)
`https://github.com/tejas0111/crosscheck` (API + rendered page). Branch `master`, 386 commits,
last push 2026-12-26 22:28 UTC, Python ~86 MB, `has_pages: true`, `has_issues: true`.

| Item | State | Issue | Cheap fix |
|---|---|---|---|
| Description | Set (174 chars, strong) | none | — |
| Homepage | `https://tejas0111.github.io/crosscheck/` | none | — |
| **Topics** | **`[]` (empty)** despite `docs/REPO_TOPICS.md` listing 10 topics | Looks unfinished to judges browsing GitHub; hurts discoverability | One command: `gh repo edit tejas0111/crosscheck --add-topic ai-agents --add-topic multi-agent --add-topic verification --add-topic audit --add-topic python ...` |
| **Releases / tags** | **0 releases, 0 tags** | No versioned artifact or changelog entry for judges | Create `v1.0.0` tag + GitHub Release with 3-line summary and link to Pages/demo |
| Issues | 0 open, 0 real issues | clean | optionally open 1–2 "known limitations / roadmap" issues |
| PRs | 8, all closed Dependabot bumps | clean | — |
| License / CoC / Security / Contributing | Apache-2.0 + all present | strong | — |
| Stars/watchers/forks | 0/0/0 (new repo, created Dec 26) | expected | no action |
| **Video host** | **No YouTube/Vimeo URL in repo**; MP4s only, 80s + 2:07 | Conflicts with `/resources` requirement (YouTube/Vimeo, Public/Unlisted, 2–4 min) | **P0:** upload 2:07 walkthrough (and 80s cut) to YouTube as Unlisted/Public and link both in README first screen + Devpost |
| README first screen | Title, one-line pitch, badges, screenshot, link row (Website, GitHub, live console, forge, Docs, demo, architecture, walkthrough, Judge pack) | Strong overall. But: hero image links to raw `.mp4` (opens file, not player); live console URL is a temporary `*.instabox.tech` sandbox (currently HTTP 200, dies when sandbox stops) given top billing over permanent Pages; `Docs` link points at raw `web/docs/index.html` on GitHub (renders source, not rendered docs); test badge "942" is hard-coded and unlinked while latest commit says 941 tests; no CI status badge | Put permanent YouTube/Vimeo link immediately after pitch; link hero image to the video host or Pages replay; move sandbox link to a "live review sandbox (temporary) — Docker Compose is durable" note; point Docs at Pages `/crosscheck/guide/`; link tests badge to CI workflow or swap for CI status badge |
| README length | 885 lines | Very long; judges skim. First screen is good, but "quick start" starts far down | Add a 4-line "Run it in 60s" block right under the hero links and a TOC/`<details>` fold for deep sections |
| Submission drafts | `submission/{SUBMISSION,BUSINESS_CASE,RELEASE_CHECKLIST}.md` present | not yet on Devpost (expected) | reuse as Devpost "About the project" text |

**Verified live links:** Pages site 200; Pages verify page 200; Pages demo mp4 200 (4,265,130 bytes);
Pages walkthrough mp4 200 (5,076,877 bytes); sandbox `/console` 200 (temporary);
repo raw demo mp4 200.

---

## Prioritized action list (for the parent session)
1. **P0 — Video compliance:** upload `crosscheck-walkthrough.mp4` (2:07, within 2–4 min) to
   YouTube/Vimeo as Unlisted/Public, put the URL on the README first screen, Pages site, and use
   it as the Devpost video field (optionally also upload the 80s cut). Currently zero
   YouTube/Vimeo links exist in the repo, and `/resources` explicitly requires YouTube/Vimeo.
2. **P0 — Eligibility check:** live overview says "Students only" / "Companies/professional
   organizations excluded"; forum questions have no reply. Confirm the submitter/team meets
   student eligibility (or email `zyrelyx@gmail.com` now; deadline Dec 31 3:15pm UTC).
3. **P0 (5 min) — GitHub topics + release:** add topics from `docs/REPO_TOPICS.md`; tag/release
   `v1.0.0` with a short note. Repo currently shows empty topics and zero releases.
4. **P1 — README tweaks:** permanent video link above the fold, hero links to video/replay
   instead of raw mp4, Docs link to Pages guide, note sandbox is temporary, fix hard-coded test
   badge / add CI badge, add a 60-second quick start block near the top.
5. **P1 — Differentiation block (zero spend):** add a short "How this differs" table citing
   veriSQL (pre-execution SQL lint), DataCharter (signed answer provenance without
   re-derivation), AuditWeave (tamper-evident trail, correctness explicitly out of scope),
   Datafold Data Diff (table-to-table reconciliation), Nominal (finance reconciliation workflows).
   This directly targets the 25% Innovation & Originality "differentiation from existing market
   tools" criterion and the 35% Architecture criterion.
6. **P2 — Cheap differentiating features (if time, no new creds/spend):**
   - DSSE/in-toto envelope export for receipts (reuses existing Ed25519 key; standards-aligned).
   - Single-file zero-install receipt verifier (stdlib only, `sqlite3` re-execution) for judges/auditors.
   - Sealed refusal/escalation record for control-total mismatches (finance audit trail).
   - Deterministic pre-flight SQL fan-out lint to pre-empt the classic join bug.

### Source URLs
- https://zyrelyx-global-ai-hackathon.devpost.com/ (live, rendered 2026-12-26)
- https://zyrelyx-global-ai-hackathon.devpost.com/rules
- https://zyrelyx-global-ai-hackathon.devpost.com/details/dates
- https://zyrelyx-global-ai-hackathon.devpost.com/resources
- https://zyrelyx-global-ai-hackathon.devpost.com/updates
- https://zyrelyx-global-ai-hackathon.devpost.com/project-gallery
- https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics/46262-eligibility-question-independent-builder-not-a-student
- https://zyrelyx-global-ai-hackathon.devpost.com/forum_topics/46318-eligibility-check-nigeria-resident-solo-student-prize-payout-multi-submit
- https://devpost.com/api/hackathons?search=zyrelyx
- https://github.com/tejas0111/crosscheck · https://api.github.com/repos/tejas0111/crosscheck · .../issues · .../pulls · .../releases · .../topics
- https://tejas0111.github.io/crosscheck/
- https://github.com/Sneha21032004/veriSQL
- https://datacharter.dev/provenance.html
- https://docs.bernstein.run/en/latest/security/audit-receipt
- https://docs.bernstein.run/en/latest/operations/datasources
- https://nominal.so/ · https://nominal.so/agents/bank-reconciliation-agents
- https://arxiv.org/html/2607.09682
- https://www.datafold.com/data-diff · https://docs.datafold.com/faq/data-reconciliation
- https://github.com/ahwrist/verified-analytics-agent
