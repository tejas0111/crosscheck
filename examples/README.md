# Crosscheck Python Examples

Small, runnable programs demonstrating the Crosscheck proof-carrying answers protocol.
All examples run from the repository root with the project's venv Python.

## Setup

```bash
# From the repo root
export PYTHONPATH=$PWD/src
# Then run any example:
python3 examples/offline_run_and_report.py
```

## Available Examples

### `examples/offline_run_and_report.py`

Run a verification protocol question offline using the Orchestrator, Settings,
EventStore, RunStore and the demo dataset — no signing key required. Outputs the
answer, status, and receipt verification result, and writes a temporary audit
report.

```bash
python3 examples/offline_run_and_report.py
```

**Output example:**

```
dataset: demo
run:     run_98b015481c11
status:  COMPLETED
answer:  $97,653.58 (2 attempts)
verified: True
report written to: /tmp/crosscheck_report_12345.html
```

### `examples/verify_sample_receipt.py`

Verify the bundled `web/assets/sample-receipt.json` against the demo dataset
using the shipped ed25519 signing key. Prints whether the signature and data
verification passes, and the detailed check results.

```bash
python3 examples/verify_sample_receipt.py
```

**Output example:**

```
receipt verified: True
signature verified: True
answer: $97,653.58
checks: 7 all passed
```

### `examples/client_smoke.py`

Lightweight smoke test: starts a local Crosscheck MCP server in-process and
issues a simple `ask` query, then verifies the receipt. Uses the TestClient
pattern from the SDK tests.

```bash
python3 examples/client_smoke.py
```

**Output example:**

```
dataset: demo
run:     run_abc123
status:  COMPLETED
answer:  $97,653.58
receipt verified: True
```

### `examples/payload.json`

A sample JSON payload matching the Crosscheck receipt schema, generated from
the demo dataset. Can be used with `verify_sample_receipt.py` or the CLI.

```bash
python3 examples/payload.json
```

Generates `examples/payload.json` with a verified receipt for the demo question.

---

## Running All Examples

```bash
cd /data/tmp/subagent-examples
PYTHONPATH=/data/tmp/subagent-examples/src python3 examples/offline_run_and_report.py
PYTHONPATH=/data/tmp/subagent-examples/src python3 examples/verify_sample_receipt.py
PYTHONPATH=/data/tmp/subagent-examples/src python3 examples/client_smoke.py
```