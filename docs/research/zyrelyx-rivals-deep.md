# Deep rival scan — 2026-12-26

Companion to [`zyrelyx-rivals-2026.md`](zyrelyx-rivals-2026.md). Access note: the
Devpost gallery and individual Devpost pages return Cloudflare 403 from this environment.
A GitHub search for the exact event phrase in README/description through 2026-12-26
returned **207 distinct repositories** (not a submission count; includes directories,
profiles and unfinished repos; private repos and entries without the phrase are missing).

## Tier 1 — rivals that should change our pitch

| Project | Evidence | Why it matters |
| --- | --- | --- |
| **AegisMesh** (`devC-here/aegismesh`, demo `devc-here.github.io/aegismesh/`) | Executable scenario `sql-fanout-revenue` joins orders, items and refunds, double-counts revenue, repairs SQL, verifies assertions and demonstrates rollback. | **Direct collision with Crosscheck's flagship demo.** We cannot win on "we catch a join fan-out" alone. Our answer: the receipt re-executes the rejected attempt, the tamper lab proves re-sealing is not enough, and scene two blocks unanimous agreement with a ledger control. |
| **Counterfoil** (`runra111/counterfoil`, demo `runra111.github.io/counterfoil/`) | Small-business month-end reconciliation; exact arithmetic authorizes bookings; unresolved items become human questions. Author reports a 311-line evaluation: unchecked model 194 correct/105 wrong; rules-only 220/0; full crew 254/0, with recorded local 4B-model replies. | Strongest storytelling/evaluation threat. It shows model errors and the value of verification. Crosscheck should label its offline policy plainly and lean on its unique re-executable receipt + ledger veto; a head-to-head baseline table is a gap. |
| **Ledgerline** (`lutimize/ledgerline`) | "The agent proposes. The ledger decides." Seven Claude tools investigate transactions; deterministic verifier controls bookings. | Clear one-sentence boundary and finance audience. Crosscheck's scene two now says the same thing with a runnable demo and receipt/verification trail. |
| **LedgerGuard** (`jeetvaraiya25-eng/LedgerGuard`) | Bank statements, ledgers, invoices; AI investigates discrepancies; independent integrity gate, benchmark and fault testing. | Finance + verification + production presentation. Crosscheck's engineering depth must be made legible, not just present. |
| **Breakwater** (`AdityaChauhanX07/breakwater`, demo `zyrelyx.onrender.com`) | Agent reliability bench: failed payment attempt (HTTP 503), recovered trial produces exactly one payment; keyless replay. | Original-vs-recovered comparison is immediately concrete. Crosscheck's original-vs-verified number + tamper lab should be equally concrete. |

## Tier 2 — same rubric points

- **ProofRelay** (`rossini193/proofrelay`): procurement evidence firewall; verified
  citations, deterministic policy, BLOCK/HOLD/READY, recomputable receipt.
- **ProofGrid** (`Swansaung0072025/Zyrelyx-Global-AI-Hackathon`): markets "proof-carrying
  agent execution" and independent claim verification for release readiness.
- **TraceForge AI** (`AnshikaSingh-Abes/TraceForge-AI`): CSV incidents, grounded
  diagnosis, sandbox repair, execution gate, hash-chained audit, rollback.
- **VeriFlow** (`aya71404/veriflow-zyrelyx-2026`): event-sourced DAG runtime, chaos
  injection, retry scheduling, replay, reliability benchmarks.
- **TrailOps** (`yoruiro-tools/trailops`): offline operations desk, guardrail review,
  hash-chained ledger.
- **DocAudit** (`ddzzhen/docaudit`): document reconciliation, anomaly detection,
  cell-level evidence provenance.
- **EvalForge** (`youssefbouktib/evalforge`): agents generate exams; judges' grading is
  inspectable.
- **VeriPulse AI** (`TranDuy-eth/veripulse-ai`): supply-chain due diligence, four
  agents, MCP server.
- **RelayMesh** (`Anant-0705/relaymesh`, Devpost `relaymesh-9ko72p`): production logs to
  remediation diff, rollback, deterministic audit, postmortem.

## Tier 3 — simple projects that can beat us

- **Fine Print** (`devpost.com/software/fine-print-pfv6yz`): paste hackathon rules; agents
  identify deadlines/timezones and disqualifying clauses. A judge instantly understands it.
- **QC Lab Copilot** (`Afar88/qc-lab-copilot`): deterministic specification checks for
  food/dairy QA with drift detection and a blocking reviewer.
- **TwinOps** (`Tomiyato/twinops`): synthetic IVF incubator incidents; Gemini planner
  proposes actions, deterministic digital twin simulates outcomes.
- **EnlaziaIQ** (`agrimjain25/EnlaziaIQ`): government benefits eligibility with
  source-linked rules and readiness checks.
- **SecondLook** (`CodeWithEugene/Zyrelyx-Global-AI-Hackathon`): check a bill/message
  before paying.
- **Guardian Agent** (Devpost indexed page): prompt-injection firewall - paste an unseen
  injection and inspect detection.
- **RepoMedic**, **What If I'm Out?**, **RepoWatch**, **SARTHI VOICE** and others were
  visible only through titles/snippets; do not infer capability from a title.

## Why simple-looking projects win (evidence)

- **Agentware 2026**: [Copyhold](https://agentwarehack.com/projects/aw396-copyhold/) took
  #1 (90.95) for CC-ing an agent to schedule one meeting - narrow, simulated participants,
  no real provider, won on constrained authority, calendar read-back and unattended run.
  [CI Coroner](https://agentwarehack.com/projects/aw473-ci-coroner/) placed #15 (88.59):
  polished dashboard/replay and 5/5 engineering/autonomy, but a human judge gave
  usefulness 3/5 and wrote: "The harder it became for me to understand what significant
  advantage AI actually provides in this particular case."
- **OpenAI Build Week 2026** winners constrain models at the edges: Sentinel (static
  analysis + bounded model review), Echo Canvas (deterministic DSP + constrained model),
  Dấu (deterministic evaluation + coaching model), Pulse (deterministic workflow).
- **Gemini 3 Hackathon**: Globot won 1st of 4,499 using mock data by default plus a human
  approval gate, with a legible operator journey.
- **Build with DataHub Agent Hackathon**: Project Blackbox (Grand Prize) enforces a
  machine evidence gate; Hindsight reports "an agent that reports its own success proves
  nothing" and verifies every write through a different API; Culprit rejected its own
  first fix that would have destroyed 87,693 rows.
- **Cautionary: Attest Fleet** (All Things Agentic, didn't place): verification of agent
  claims is not self-evidently compelling; its post-mortem cites opening on a number not
  a person, no concrete result, unfinished blog/social and no live uncut task.

## Priority changes built from this evidence

1. **Lead with the board-deck number and the caught $18,069.05 error**, not "multi-agent
   protocol". Identity: "the verification layer your analytics agent calls".
2. **Scene two - both methods agree, the ledger disagrees -> block publication.** This is
   the strongest answer to AegisMesh-style fan-out collisions and the same-author limit.
   Implemented with `config/reconciliation.example.json` and a landing/console entry.
3. **Tamper lab `/verify`** - edit a real receipt, recompute the seal, re-verify; a forged
   receipt with a valid seal still fails re-execution. This is the moment a chat wrapper
   cannot copy and a judge can touch in 20 seconds.
4. **Re-cut the film** around the board-deck stake, the ledger block and the tamper lab;
   move test counts/coverage/benchmarks to the judge pack and walkthrough.
5. **Say who pays**: analytics/finance team preparing a board-level or audited report;
   per-verified-answer pricing like consumption meters already accepted in the market.
6. **Do not claim real model execution**: no model key exists here. Keep the recording
   labelled offline policy; the model gateway is tested with a scripted loopback.
