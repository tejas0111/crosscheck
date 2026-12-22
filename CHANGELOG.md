# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning: SemVer.

## [Unreleased]

### Added

- Metric-agnostic verification: net revenue, order count and average order value, each
  with its own naive query and independent row-level re-derivation (join fan-out for sums,
  joined-row counting for counts, and both for AOV).
- Metric-aware claims, displays (`55 orders` vs `$97,653.58`), adjudicator critiques and
  receipt inputs; receipts re-verify the exact metric that produced them.
- Console example chips for the new metrics, and tests proving each metric disputes and
  then reconciles.
- Dataset registry with validated CSV uploads, dataset selection in the console, and a
  runs history page.
- Graceful model fallback to the offline policy, recorded as a `model.fallback` event.
- Operational middleware: request ids, timing, security headers + CSP, rate limiting,
  optional bearer auth, and Prometheus/JSON metrics.
- SEO/404 surface: robots.txt, a request-aware sitemap, Open Graph tags with an injected
  base URL, and a designed 404 page.
- Proof-carrying receipts now include the rejected attempt and the adjudicator's ruling;
  `crosscheck verify` re-executes the wrong method too, so a receipt proves the correction.

- MCP server (`crosscheck mcp`) exposing `ask_data`, `verify_receipt` and `list_datasets`
  over stdio JSON-RPC, with tests for framing and every tool.
- Python SDK (`crosscheck.client`) and an integration test against a real uvicorn server.
- Resume is exposed (`crosscheck resume`, `POST /api/runs/{id}/resume`) and tested by
  crashing a run mid-challenge and completing it from the event log.
- A reproducible benchmark (`scripts/bench.py` -> `docs/BENCHMARK.md`): median 13 ms per
  full disputed run, 15.6 runs/s at concurrency 8.

- `crosscheck list` and `crosscheck show <run_id>` for inspecting stored runs.
- Deployment guide, pre-commit hooks, Dependabot, CodeQL, EditorConfig and gitattributes.

## [0.1.0] - 2026-12-22

The first release, built for the Zyrelyx Global AI Hackathon 2026.

### Added

- **Protocol engine** with an explicit state machine and enforced invariants: no
  acceptance without two artifacts, no acceptance when both methods are the same, no
  published answer from an escalated run.
- **Event-sourced run log**: append-only SQLite, hash-chained events, chain verification,
  state projection and replay-based resume.
- **Four agent roles** - Planner, Analyst, Verifier, Adjudicator - with pydantic output
  schemas, one repair attempt on invalid JSON, and artifact-grounded values.
- **Tool sandbox**: read-only in-memory SQLite with statement allowlist, row cap, time
  limit and truncation flag; independent row-level recompute that quantifies join fan-out.
- **Dispute loop**: adjudication from artifacts, targeted critique, bounded retries, and
  escalation with no answer when unresolved.
- **Model gateway**: any OpenAI-compatible endpoint, plus a deterministic offline policy
  so the demo and tests are reproducible without a key.
- **Receipts**: sealed answer records that re-execute both methods and check artifact
  hashes; `crosscheck verify` fails when the dataset changed.
- **Web console**: live SSE transcript, docket, receipt with verification, replay mode.
- **HTTP API** and **CLI** (`run`, `verify`, `serve`).
- **Docs**: getting started, concepts, architecture, reference, a worked tutorial.
- **Hardening**: per-run budgets and circuit breaker, prompt-injection-aware prompts,
  no filesystem tool, thread-safe stores.
- **Test suite**: protocol invariants, event tamper detection, sandbox escapes, fan-out
  reconciliation, agent repair loop, API and an end-to-end disputed run.
