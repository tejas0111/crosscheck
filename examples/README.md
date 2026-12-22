# Examples

Small, runnable programs against the Crosscheck API, MCP server and SDK. Start the
server first:

```bash
crosscheck serve --port 8000
```

## `sdk_quickstart.py`

Ask one question, print only the verified answer, and re-check the receipt.

```bash
python examples/sdk_quickstart.py
```

Real output (run ids vary):

```
dataset: demo
run:     run_98b015481c11
status:  COMPLETED
answer:  $97,653.58 (2 attempts)
receipt: 99b7dc01b781da64 verified
```

## `upload_dataset.py`

Generate the demo CSVs in memory, upload them as a new dataset through the SDK, run
an order-count question against it, then delete it.

```bash
python examples/upload_dataset.py
```

```
uploaded sdk-example: {'orders': 620, 'order_items': 1518, 'refunds': 160} sha 1c0eb393dea4
answer: 55 orders
deleted sdk-example
```

## `mcp_config.json`

Client configuration for the MCP server (`crosscheck mcp`). Merge the
`mcpServers.crosscheck` entry into your MCP client's config; it exposes
`ask_data`, `verify_receipt` and `list_datasets` to any agent that supports MCP.

## Command line equivalents

```bash
crosscheck run "What was net revenue in Q3 for enterprise customers?"
crosscheck run "What was net revenue in Q3 for enterprise customers?" --json > receipt.json
crosscheck verify receipt.json --dataset data/demo
crosscheck list
crosscheck show <run_id>
crosscheck mcp
```
