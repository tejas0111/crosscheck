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
```

## Methods

| Method | Returns |
| --- | --- |
| `health()` | service status, dataset hash, model mode |
| `datasets()` | the dataset registry |
| `upload_dataset(name, files: dict[str, bytes])` | the stored dataset info |
| `create_run(question, dataset="demo", pace_ms=0, idempotency_key=None)` | `run_id` (pass a key to make retries safe) |
| `runs(limit=20, offset=0)` | the paginated run list |
| `get_run(run_id)` | `RunResult` |
| `wait(run_id, timeout=30, poll=0.1)` | `RunResult` once terminal |
| `ask(question, dataset="demo", timeout=30)` | create + wait |
| `receipt(run_id)` | the sealed receipt JSON |
| `verify(run_id)` | `{ok, checks}` |
| `resume(run_id, timeout=30)` | request a resume and wait for the result |
| `delete_dataset(name)` | remove an uploaded dataset |
| `close()` / `with Client(...)` | release the HTTP connection |
| `stats()` | process and run metrics |

`RunResult` has `run_id`, `status`, `answer`, `receipt_hash`, `claims` and a
`verified` convenience property.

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
