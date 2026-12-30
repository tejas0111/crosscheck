# Crosscheck Repository Map

## Architecture

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — overall system design, protocol, event sourcing, trust boundaries
- [`src/crosscheck/protocol.py`](../src/crosscheck/protocol.py) — invariants and state machine
- [`src/crosscheck/orchestrator.py`](../src/crosscheck/orchestrator.py) — budgets, retries, adjudication, resume
- [`src/crosscheck/tools/`](../src/crosscheck/tools/) — SQL sandbox, recompute, query execution
- [`src/crosscheck/agents/`](../src/crosscheck/agents/) — Planner, Analyst, Verifier, Adjudicator typed contracts
- [`src/crosscheck/receipts.py`](../src/crosscheck/receipts.py) — sealed receipt artifacts and verification
- [`docs/adr/`](adr/) — Architecture Decision Records

## Source Modules

- [`src/crosscheck/`](../src/crosscheck/) — main package source
- [`src/crosscheck/dataset.py`](../src/crosscheck/dataset.py) — dataset generation and seed data
- [`src/crosscheck/metrics.py`](../src/crosscheck/metrics.py) — built-in metric definitions
- [`src/crosscheck/metric_contracts.py`](../src/crosscheck/metric_contracts.py) — metric contracts
- [`src/crosscheck/bundle.py`](../src/crosscheck/bundle.py) — audit report and bundle helpers
- [`src/crosscheck/tolerance.py`](../src/crosscheck/tolerance.py) — tolerance policy configuration

## Tests

- [`tests/`](../tests/) — full test suite (1,281 tests collected)
- [`tests/test_protocol.py`](../tests/test_protocol.py) — protocol invariants and disputed runs
- [`tests/test_e2e.py`](../tests/test_e2e.py) — end-to-end disputed run, crash-resume, receipt proof
- [`tests/test_tolerance.py`](../tests/test_tolerance.py) — tolerance policy tests
- [`tests/test_site_assets.py`](../tests/test_site_assets.py) — site assets tests
- [`tests/test_pages_build.py`](../tests/test_pages_build.py) — pages build tests

## Docs

- [`docs/`](./) — complete documentation set
- [`docs/JUDGE_PACK.md`](JUDGE_PACK.md) — two-minute orientation for judges
- [`docs/FAQ.md`](FAQ.md) — questions judges ask
- [`docs/SCENARIOS.md`](SCENARIOS.md) — live scenes with commands and outputs
- [`docs/BENCHMARK.md`](BENCHMARK.md) — performance benchmarks
- [`SUPPORT.md`](../SUPPORT.md) — where to ask questions vs security reports

## Demo Assets

- [`assets/`](assets/) — charts
- [`screenshots/`](screenshots/) — screenshot gallery
- [`demo/`](demo/) — walkthrough video and transcripts
- [`scripts/`](../scripts/) — demo and automation scripts

## CI

- [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) — full CI (lint, types, tests, protocol, oracle, MCP)
- [`bash scripts/verify.sh`](../scripts/verify.sh) — one-command lint/types/tests/oracle/MCP
