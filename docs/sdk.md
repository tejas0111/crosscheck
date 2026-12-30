# Python SDK

A small synchronous client for the HTTP API. It has no dependency beyond `httpx`
(already a project dependency).

```python
from crosscheck.client import Client

with Client("http://localhost:8000") as cc:
    result = cc.ask("What was net revenue in Q3 for enterprise customers?")
    print(result.answer["display"])   # $97,653.58
    print(result.verified)            # True
    print(cc.verify(result.run_id)["ok"])  # True
    receipt = cc.receipt(result.run_id)
    print(cc.verify_receipt(receipt)["verified"])  # 1
```

## Methods

| Method | Returns |
| --- | --- |
| `health()` | service status, dataset hash, model mode |
| `whoami()` | `actor`, `role` and dataset `scopes` for the current token |
| `datasets()` | the dataset registry |
| `upload_dataset(name, files: dict[str, bytes])` | stored dataset info for CSV or Parquet files |
| `create_run(question, dataset="demo", pace_ms=0, idempotency_key=None)` | `run_id` (pass a key to make retries safe) |
| `runs(limit=20, offset=0)` | the paginated run list |
| `get_run(run_id)` | `RunResult` |
| `detail(run_id)` | full run detail JSON, including `run` and `chain_valid` |
| `wait(run_id, timeout=30, poll=0.1)` | `RunResult` once terminal |
| `ask(question, dataset="demo", timeout=30)` | create + wait |
| `receipt(run_id)` | the sealed receipt JSON |
| `verify(run_id)` | `{ok, checks, external_truth}` |
| `report(run_id)` | self-contained HTML audit report string |
| `bundle(run_id)` | verification bundle zip bytes (`receipt.json`, `data/`, `report.html`, ...) |
| `verify_receipt(receipt)` | `{ok, count, verified, receipts}` (each receipt includes `external_truth`) for one receipt dict or a non-empty list |
| `verify_many(receipts)` | same verification report for a non-empty list |
| `resume(run_id, timeout=30)` | request a resume and wait for the result |
| `delete_dataset(name)` | remove an uploaded dataset |
| `close()` / `with Client(...)` | release the HTTP connection |
| `stats()` | process and run metrics |

`RunResult` includes `run_id`, `status`, `answer`, `receipt_hash`, `claims`,
`assurance`, `model_mode`, `external_truth` and a `verified` convenience property.
`external_truth` is true only when the receipt binds an independent oracle or an
applied operator-supplied control total; same-snapshot receipts carry false. If the
server publishes no answer, check `escalation` for a refusal or `failure` for an error.

## Compare quarters and verify both receipts

`answer` covers the first part. `parts` lists the additional runs. For a
comparison, use `comparison["parts"]` to get **both** run IDs in label order.
Other questions can populate `ranking` or `series` instead.

```python
with Client() as cc:
    result = cc.ask("How much did net revenue change from Q2 to Q3 for enterprise customers?")
    comparison = result.comparison
    if comparison is not None:
        print(comparison["labels"], comparison["values"])  # Q2 and Q3, in order
        print(f"Change: ${comparison['delta']:,.2f}")       # Change: $46,286.10
        receipts = [cc.receipt(part["run_id"]) for part in comparison["parts"]]
        report = cc.verify_many(receipts)
        print(report["verified"], "of", report["count"])  # 2 of 2
```

`verify(run_id)` checks a stored run. `verify_receipt` and `verify_many` replay
submitted receipts against datasets available to the server without looking up
the original runs. Check `ok` for overall success and `receipts` for individual
checks. An empty list raises `ValueError` before sending a request.

## Errors

Every non-2xx response raises `CrosscheckError` with the server's `detail` and the
`status_code`:

```python
from crosscheck.client import Client, CrosscheckError

with Client() as cc:
    try:
        cc.ask("What was net revenue in Q3?", dataset="does-not-exist")
    except CrosscheckError as exc:
        print(exc.status_code, exc)   # 404 HTTP 404: unknown dataset 'does-not-exist'
```

## Testing

`tests/test_client.py` starts a real uvicorn server in a thread and exercises the SDK
against it - health, datasets, ask, receipt, verification and the error surface. No
mocks.
