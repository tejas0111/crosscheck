#!/usr/bin/env bash
# One command that proves the repo is healthy: lint, types, tests, a real protocol
# run with receipt verification, and the MCP server. The same script runs in CI.
#
#   bash scripts/verify.sh
#
# Exit code 0 only if every check passes.

set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-.venv/bin/python}"
LOG="$(mktemp -t crosscheck-verify.XXXXXX)"
pass=0
fail=0
failures=()

step() {
  local name="$1"
  shift
  if "$@" >"$LOG" 2>&1; then
    printf '  PASS  %s\n' "$name"
    pass=$((pass + 1))
  else
    printf '  FAIL  %s\n' "$name"
    sed 's/^/        /' "$LOG" | tail -20
    fail=$((fail + 1))
    failures+=("$name")
  fi
}

demo_run() {
  receipt="$(mktemp "${TMPDIR:-/tmp}/crosscheck-receipt.XXXXXX.json")"
  trap 'rm -f "${receipt:-}"' RETURN
  "$PY" -m crosscheck.cli run \
    "What was net revenue in Q3 for enterprise customers?" \
    --dataset data/demo --json >"$receipt" 2>/dev/null || return 1
  "$PY" -m crosscheck.cli verify "$receipt" --dataset data/demo \
    | grep -q "RECEIPT VERIFIED"
  trap - RETURN
}

oracle_run() {
  local dir receipt
  dir="$(mktemp -d "${TMPDIR:-/tmp}/crosscheck-oracle.XXXXXX")"
  receipt="$(mktemp "${TMPDIR:-/tmp}/crosscheck-oracle-receipt.XXXXXX.json")"
  trap 'rm -rf "${dir:-}" "${receipt:-}"' RETURN
  "$PY" scripts/make_demo_oracle.py "$dir" || return 1
  CROSSCHECK_ORACLE_DATASET="$dir" CROSSCHECK_REQUIRE_ORACLE=1 \
    "$PY" -m crosscheck.cli run \
    "What was net revenue in Q3 for enterprise customers?" \
    --dataset data/demo --json >"$receipt" 2>/dev/null || return 1
  grep -q '"assurance": "independent-source"' "$receipt" || return 1
  CROSSCHECK_ORACLE_DATASET="$dir" CROSSCHECK_REQUIRE_ORACLE=1 \
    "$PY" -m crosscheck.cli verify "$receipt" --dataset data/demo \
    | grep -q "RECEIPT VERIFIED"
  trap - RETURN
}

mcp_smoke() {
  printf '%s\n' \
    '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{}}}' \
    '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
    | "$PY" -m crosscheck.cli mcp 2>/dev/null \
    | grep -q '"ask_data"'
}

echo "Crosscheck verification ($ROOT)"
echo
step "lint (ruff)"        .venv/bin/ruff check src tests scripts
step "types (mypy)"       .venv/bin/mypy src
step "tests (pytest)"     "$PY" -m pytest -q
step "protocol run"      demo_run
step "independent oracle (demo fixture)" oracle_run
step "MCP server"        mcp_smoke

echo
if [ "$fail" -eq 0 ]; then
  echo "ALL CHECKS PASSED ($pass)"
  rm -f "$LOG"
  exit 0
fi
echo "$fail FAILED, $pass passed: ${failures[*]}"
echo "(full log: $LOG)"
exit 1
