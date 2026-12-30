# Using Crosscheck as an MCP tool

Crosscheck ships an MCP server, so an agent that can call tools can stop guessing
numbers. It speaks JSON-RPC 2.0 over stdio - the standard MCP stdio transport.

```bash
crosscheck mcp
```

## Client configuration

Any MCP client that supports stdio servers works. A typical entry:

```json
{
  "mcpServers": {
    "crosscheck": {
      "command": "crosscheck",
      "args": ["mcp"],
      "env": {
        "CROSSCHECK_DATASET": "/app/data/demo",
        "CROSSCHECK_DATA_DIR": "/data"
      }
    }
  }
}
```

If you run from a checkout instead of an install, use
`"command": "uv", "args": ["run", "crosscheck", "mcp"]` or the absolute path to the
console script.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `ask_data` | `question` (string, required), `dataset` (string, default `demo`) | JSON: `run_id`, `status`, `dataset`, `answer` (or `null`), `receipt_hash`, `verdicts`, `rulings`, `parts`, `comparison`, `ranking` |
| `verify_receipt` | `receipt` (object, required) | JSON: `ok`, `external_truth` and `checks` (including `seal`, `dataset`, `external_truth.consistent`, `tolerance.policy` when applicable, method checks and `answer`). MCP verifies without the event log. |
| `list_datasets` | none | JSON array of `{name, sha256, tables, source, created_at}` |

`parts` lists every run in plan order, even for a single answer. Each part has
its own `run_id`, `status`, `dataset`, `answer`, `receipt_hash`, `verdicts` and
`rulings`. The top-level fields describe the first run. For monthly results,
read all of `parts`; for changes or winners, use `comparison` or `ranking`.
If any part lacks a verified answer or receipt, or a requested comparison is
missing, the top-level `status` is `ESCALATED` and `answer` is `null`.

Example `ask_data` results on `demo` (abbreviated):

```jsonc
// How much did net revenue change from Q2 to Q3 for enterprise customers?
{"status":"COMPLETED", "parts":[{"run_id":"a"},{"run_id":"a-p1"}], "ranking":null,
 "comparison":{"labels":["Q2 2026","Q3 2026"], "values":[51367.48,97653.58],
               "delta":46286.10, "parts":[{"run_id":"a"},{"run_id":"a-p1"}]}}

// Which segment had the highest net revenue in Q3?
{"status":"COMPLETED", "parts":[{"run_id":"b"},{"run_id":"b-p1"},{"run_id":"b-p2"}],
 "comparison":null, "ranking":{"direction":"highest", "dimension":"segment",
 "ranking":[{"label":"midmarket","value":107655.67}, {"label":"enterprise","value":97653.58},
            {"label":"smb","value":88172.10}]}}
```

## Example session

```jsonc
// ->
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{}}}
// <-
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{"listChanged":false}},"serverInfo":{"name":"crosscheck","version":"0.1.0"}}}

// ->
{"jsonrpc":"2.0","method":"notifications/initialized"}

// ->
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"ask_data","arguments":{"question":"What was net revenue in Q3 for enterprise customers?"}}}
// <-
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"{ \"status\": \"COMPLETED\", \"answer\": { \"display\": \"$97,653.58\", ... } }"}],"isError":false}}
```

## Behaviour and security

- Each `ask_data` call runs the full protocol against the named dataset and persists
  the run in `CROSSCHECK_DB`, so `verify_receipt` can re-check it later.
- The server has the same guardrails as the web app: read-only in-memory SQL, row and
  time limits, per-run budgets, schema-validated agent output.
- Invalid arguments come back as a tool result with `isError: true`, never as a crashed
  server.
- No filesystem or network tool is exposed to the agents.

## Tests

`tests/test_mcp.py` covers discovery, every tool, error handling, notifications and the
real stdio framing through a subprocess. `tests/test_mcp_multipart.py` covers
per-part receipts, comparisons, rankings and incomplete results.
