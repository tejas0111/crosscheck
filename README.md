# Crosscheck

**Check an analytics agent’s SQL answer with a second calculation, then replay both from a receipt.**

[![CI](https://github.com/tejas0111/crosscheck/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/tejas0111/crosscheck/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-143348.svg)](pyproject.toml)
[![1,288 tests collected](https://img.shields.io/badge/tests-1%2C288%20collected-14745B.svg)](#testing-and-quality)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-14745B.svg)](LICENSE)

**[30-second demo](docs/QUICK_DEMO.md)** · [Live console](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console) · [Static replay](https://tejas0111.github.io/crosscheck/) · [Run locally](#run-locally-without-a-model-key) · [Documentation](#documentation) · [Judge pack](docs/JUDGE_PACK.md)

**A model’s SQL missed $19,201 in March enterprise revenue.** An inner join dropped every order without a refund. Crosscheck rejected **$8,782.67** and requested a retry. With a `LEFT JOIN`, the query matched the independent calculation: **$27,983.67**.

Open [Rejected attempt in the March report](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report), compare the [two queries](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/events.json), or [replay both attempts](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_9be9faf8b3f3-p2) (26/26 checks). This is a recorded model run on synthetic orders.

**[Watch the launch film: The missing $19,201](docs/demo/crosscheck-launch-v2.mp4)** (78.25 s, 1080p, captioned) · [Captions (VTT)](docs/demo/crosscheck-launch-v2.vtt) · [Film notes and evidence](docs/demo/NOTES-v2.md)

Recorded verifier footage and a synthesized voiceover show how Crosscheck caught the missing orders and detected a $1 edit to the receipt. All orders are synthetic.

## Why this is different

| Question | What you can check |
| --- | --- |
| Did the SQL produce the right number? | The Verifier computes the metric without using the proposed SQL. If a dispute can’t be resolved within budget, the protocol escalates without publishing an answer. |
| What if the SQL was right? | In the [average order value report](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_f937de1c17e2/report), **Crosscheck** picked revenue ($97,653.58) from a correct multi-column result. A single-column retry confirmed **$1,775.52** per order (26/26). |
| Can I change a receipt and recompute its checksum? | In the [tamper lab](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify), wait for the sample’s 26/26, leave **Re-seal after tampering** on, then click **Edit the answer (+$1)**. Replay catches the mismatch. Restore the receipt to pass again. |
| What happens on a clean run? | [Replay Q3 in the console](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console?run=run_31960e12fefa). The console automatically verifies the receipt on arrival. This live-model example passed on the first attempt (18/18). |

[![Console showing the recorded Q3 model run and its verified result](docs/screenshots/console-live.png)](https://tejas0111.github.io/crosscheck/demo/)

[Technical walkthrough (2:07)](docs/demo/crosscheck-walkthrough.mp4) · Earlier Q3 cuts: [80 seconds](https://tejas0111.github.io/crosscheck/demo/) and [60 seconds](docs/demo/crosscheck-demo-60s.mp4) · [Screenshot gallery](docs/screenshots/README.md)

The interactive host is temporary and model calls can hit provider quotas. Use the static replay or run a fresh dispute locally.

## Run locally without a model key

From the repository root, choose Docker or Python. Both use the deterministic offline policy by default on a clean checkout.

### Docker

```bash
docker build -t crosscheck .
docker run --rm -p 127.0.0.1:18080:8000 crosscheck
```

Open the [local console](http://127.0.0.1:18080/console) and click **Run the protocol**. The offline policy deliberately double-counts items on its first attempt. Watch Q3 enterprise revenue change from **$115,722.63 → $97,653.58**, then try the [local tamper lab](http://127.0.0.1:18080/verify).

### Python 3.11+ · Bash

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,signing]'
crosscheck verify web/assets/sample-receipt.json --dataset data/demo
export CROSSCHECK_MODEL_BASE_URL=''
crosscheck run 'What was net revenue in Q3 for enterprise customers?' \
  --db .venv/demo.db --json > .venv/receipt.json
crosscheck verify .venv/receipt.json --dataset data/demo --db .venv/demo.db
```

Look for **26/26** portable checks on the sample and `RECEIPT VERIFIED` on both runs. The fresh run also checks the local event history. To open the same console as Docker, run `crosscheck serve --host 127.0.0.1 --port 18080`.

- `python scripts/oracle_demo.py` checks a reformatted demo extract. It demonstrates the oracle workflow, not an independent ledger.
- `python scripts/online_demo.py` uses a scripted loopback HTTP server. For a real model, [configure an OpenAI-compatible endpoint](docs/ONLINE_DEMO.md) in a fresh shell. Model failures stop the run by default; policy fallback is opt-in and labeled `online-fallback`.

## From question to receipt

[![The CLI, API and MCP share an orchestrator. Read-only SQL and independent recomputation produce separate artifacts for the receipt.](web/assets/diagrams/system.svg)](docs/DIAGRAMS.md)

**Snapshot integrity gate.** Before executing SQL, Crosscheck checks known primary keys for uniqueness and verifies that child rows reference existing parents. Duplicate refund IDs or orphaned child rows trigger escalation with the offending IDs and no receipt. The gate cannot validate arbitrary relationships in custom schemas. See the [threat model](docs/THREAT_MODEL.md).

1. **Plan.** Resolve the metric, filters and time period. The Analyst proposes read-only SQL. Crosscheck uses the executed result as evidence for the claim.
2. **Challenge.** The Verifier uses a separate implementation: a Python row walk or, for supported built-ins, a database-side recomputation. The [protocol](web/assets/diagrams/protocol.svg) requires distinct methods and agreement within tolerance. An adjudicator can guide a retry but cannot approve a number directly.
3. **Replay.** The [receipt](web/assets/diagrams/receipt.svg) binds the definition, data hash, calculation artifacts, policy and event digest. Portable verification reruns accepted and recorded rejected calculations. It checks ruling structure, not the quality of the reasoning.

### Verify the March bundle offline

After the Python setup, download the [March bundle](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/bundle) once. The verification step needs neither the service nor a model.

```bash
curl -fsS -o .venv/march.zip 'https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/bundle'
python -m zipfile -e .venv/march.zip .venv/march
crosscheck verify .venv/march/receipt.json --dataset .venv/march/data
```

```text
[PASS] rejected[0].sql.value: expected 8,782.67, got 8,782.67
[PASS] accepted[0].sql.value: expected 27,983.67, got 27,983.67
```

The [API](docs/API_REFERENCE.md) exposes `GET /api/runs/{id}/bundle` and `POST /api/verify` for replay against available data. The ZIP carries an event digest, **not the log**. To check the chain and stored receipt, use `POST /api/runs/{id}/verify` or add `--db` with the original run database. This distinction also applies to the [technical walkthrough](https://tejas0111.github.io/crosscheck/assets/walkthrough.mp4) at 1:10–1:24.

> **Bundles contain the full raw snapshot**, including customer IDs even for filtered questions. Share only with authorized reviewers. For review without CSVs, inspect `GET /api/runs/{id}/receipt` for sensitive questions, SQL and results before sharing.

## What verification means

**Check the definition and filters first.** Q3 enterprise booked net revenue is **$97,653.58** across all statuses and **$89,558.33** for completed orders only. Both use the [same metric definition](docs/METRIC_DEFINITIONS.md). Two methods written by the same project can share a mistake or agree on the wrong KPI.

| Boundary | Default and operator controls |
| --- | --- |
| Source data | March has `same-snapshot` assurance and `external_truth: false`. A bound oracle dataset or applied [control total](config/reconciliation.example.json) sets `external_truth: true`. Disagreement blocks publication. The operator must establish independence and completeness. |
| Scope | [Custom contracts](docs/METRIC_CONTRACTS.md) support a bounded set of joins, filters and aggregations. Start with the [example contract](config/metrics.example.json). Unsupported scopes can escalate; a receipt is no guarantee of natural-language understanding. |
| Tolerance | Default: `0.01` absolute, `0` relative. The larger allowance wins. A widened policy needs matching verifier configuration, a trusted signature or event provenance. An unsigned receipt cannot authorize its own wider tolerance. |
| Issuer | A checksum alone cannot authenticate an issuer. Local receipts can be unsigned. The `signing` extra supports Ed25519 verification with the [demo public key](config/receipt-public-key.pem). Configure `CROSSCHECK_RECEIPT_KEY` separately for your issuer. |
| Workspace | `--workspace` or `CROSSCHECK_WORKSPACE` scopes local SQLite and runtime paths. One API process serves one [workspace](web/assets/diagrams/workspace.svg). This does not partition external databases or provide per-token tenancy. |

The disposable demo accepts anonymous writes. Keep private data off it. See the [threat model](docs/THREAT_MODEL.md) and [deployment guide](docs/DEPLOYMENT.md) for authentication, database permissions, signing and retention.

## Evidence and performance

The [service audit](docs/checkpoint-11.md) recorded **58 runs: 56 completed, 2 escalated**, across modes and including child runs. The [online evidence report](docs/MODEL_EVIDENCE.md) excludes 24 children (including March `run_9be9faf8b3f3-p2`) and 9 offline parents. That leaves **25 top-level online questions: 23 completed, 2 escalated**. All **23/23** completed receipts re-verified locally from bundles. [Replay coverage](docs/assets/charts/coverage.svg) measures reproducibility, not answer accuracy.

**Online duration.** The 23 completed questions took **69.518 s median** and **255.138 s p95** through the last result. These uncontrolled observations include child runs, retries and provider delays.

[![Online duration: median 69.518 seconds for completions and 56 seconds including escalations; both p95s were 255.138 seconds](docs/assets/charts/online-duration.svg)](docs/MODEL_EVIDENCE.md)

**Local execution.** On 50,000 synthetic orders, SQLite and DuckDB both returned **$7,012,448.57**. This [local comparison](docs/benchmark-latest.json) measures a different workload from online latency. The [three-backend chart](docs/assets/charts/three-backends.svg) comes from a separate run; its Python memory figures exclude the PostgreSQL server.

[![Local benchmark: SQLite 31,131 ms and 457 MB peak RSS; DuckDB 3,128 ms and 338 MB](docs/assets/charts/local-backends.svg)](docs/DUCKDB.md)

See the [Mermaid diagrams and chart sources](docs/DIAGRAMS.md), [benchmark methodology](docs/BENCHMARK.md) and [reproduction guide](docs/REPRODUCE.md). The offline throughput results do not predict hosted model latency.

## Testing and quality

**1,288 tests collected** is a suite size, not a pass rate. [CI](.github/workflows/ci.yml) runs Python 3.11 and 3.12 with PostgreSQL fixtures, ten mutation shards, and a Docker build and health smoke test. Optional backends require their extras and fixtures.

```bash
bash scripts/verify.sh           # lint, types, tests, protocol, oracle fixture and MCP
python scripts/mutate.py --check # validate the mutation catalogue, not detection rates
```

Round 7 added guards for Unicode digits, punctuated cohort questions and ambiguous averages. A subsequent [664-question semantic audit](docs/SEMANTIC_AUDIT.md) found eight classes of errors, including ignored predicates. After fixes, the same corpus produced **292 completions and 372 escalations**, with no incorrect completions observed in that corpus. [Additional scope tests](tests/test_e2e.py) cover repeated metrics and ambiguous populations during certification and replay.

## Documentation

| Goal | Start here |
| --- | --- |
| Try the product | [Quick demo](docs/QUICK_DEMO.md) · [Guide](https://tejas0111.github.io/crosscheck/guide/) · [Scenarios](docs/SCENARIOS.md) · [FAQ](docs/FAQ.md) |
| Integrate | [CLI reference](docs/CLI_REFERENCE.md) · [API reference](docs/API_REFERENCE.md) · [Python SDK](docs/sdk.md) · [MCP server](docs/mcp.md) · [Configuration](.env.example) |
| Understand the design | [Repository map](docs/REPO_MAP.md) · [Architecture](docs/ARCHITECTURE.md) · [Diagrams](docs/DIAGRAMS.md) · [Design decisions](docs/adr) |
| Review assurance | [Metric definitions](docs/METRIC_DEFINITIONS.md) · [Threat model](docs/THREAT_MODEL.md) · [Semantic audit](docs/SEMANTIC_AUDIT.md) · [Evaluation](docs/EVALUATION.md) |
| Compare workloads | [DuckDB](docs/DUCKDB.md) · [PostgreSQL](docs/POSTGRES.md) · [Scale study](docs/SCALE.md) · [Load test](docs/LOADTEST.md) · [Alternative tools](docs/COMPETITORS.md) |
| Review the hackathon entry | [Event brief](docs/brief.md) · [Demo script](docs/DEMO_SCRIPT.md) · [Demo notes](docs/demo/NOTES.md) · [Project snapshot](docs/STATE.md) · [Progress log](docs/PROGRESS.md) · [Case study](docs/CASE_STUDY.md) · [Examples](examples/README.md) |

## Community and license

[Contributing](CONTRIBUTING.md) · [Support](SUPPORT.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Report a security issue](SECURITY.md) · [Changelog](CHANGELOG.md) · [Cite Crosscheck](CITATION.cff)

Licensed under [Apache-2.0](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for credits and dependency licenses.
