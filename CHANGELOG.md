# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning: SemVer.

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
