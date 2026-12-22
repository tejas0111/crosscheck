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
| `ask_data` | `question` (string, required), `dataset` (string, default `demo`) | JSON: `run_id`, `status`, `answer` (or `null`), `receipt_hash`, `verdicts`, `rulings` |
| `verify_receipt` | `receipt` (object, required) | JSON: `ok` and every check (`seal`, `dataset`, each accepted and rejected method, `answer`) |
| `list_datasets` | none | JSON array of `{name, sha256, tables, source, created_at}` |

`ask_data` only returns an answer when two independent methods agree. If the run
escalates, `answer` is `null` - the tool reports the truth instead of a guess.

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
real stdio framing through a subprocess.
