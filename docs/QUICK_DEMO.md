# Crosscheck in 30 seconds

**No setup or model key.** Start with a recorded live-model run on synthetic orders.

1. **0–10s · Find the missing $19,201.** Open [March → Rejected attempt](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report). An inner join dropped orders without refunds. The independent row calculation caught it. In the [events](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/events.json), find the `LEFT JOIN` retry: **$8,782.67 → $27,983.67**. [Replay both attempts](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_9be9faf8b3f3-p2) (26/26) or [download the bundle](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/bundle).
2. **10–20s · Change the answer.** Open the [tamper lab](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify). Wait for the sample's 26/26, leave **Re-seal after tampering** checked and click **Edit the answer (+$1)**. The answer fails against the evidence. **Restore the real receipt** to pass again.
3. **20–30s · Watch automatic verification.** [Replay Q3 in the console](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/console?run=run_31960e12fefa). The console checks the receipt when it arrives. This run passed on attempt one (18/18 portable checks). See [API docs](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/docs) for `POST /api/verify`.

**Cold sandbox or HTTP 429?** The host is temporary; fresh model calls can exhaust free-tier quota. [Static Pages](https://tejas0111.github.io/crosscheck/) replays Q3 without a backend. For interactive checks, run locally below.

**Another failure mode:** In [Q3 average order value](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_f937de1c17e2/report), the SQL returned the right AOV. Crosscheck extracted revenue ($97,653.58) instead. A single-column retry verified **$1,775.52** (26/26).

## Run a fresh correction locally

From the repository root, choose **Docker** or **Python 3.11+** (Bash):

```bash
docker build -t crosscheck-quickdemo .
docker run --rm -p 127.0.0.1:18080:8000 crosscheck-quickdemo
```

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev,signing]'
CROSSCHECK_MODEL_BASE_URL='' .venv/bin/crosscheck serve --host 127.0.0.1 --port 18080
```

Open the [local console](http://127.0.0.1:18080/console) and click **Run the protocol** on the default Q3 question. The offline policy double-counts items, then corrects **$115,722.63 → $97,653.58**. Try the [local lab](http://127.0.0.1:18080/verify). Stop with Ctrl+C.

## Verify and generate a report offline

After the Python install (the `signing` extra enables signature checks):

```bash
.venv/bin/crosscheck verify web/assets/sample-receipt.json --dataset data/demo
CROSSCHECK_MODEL_BASE_URL='' .venv/bin/crosscheck run \
  'What was net revenue in Q3 for enterprise customers?' --db .venv/demo.db --json > .venv/receipt.json
run_id=$(.venv/bin/python -c 'import json, sys; print(json.load(sys.stdin)["run_id"])' < .venv/receipt.json)
.venv/bin/crosscheck report "$run_id" --db .venv/demo.db --out .venv/report.html
```

Expect 26 `[PASS]` lines and `RECEIPT VERIFIED` for the sample, then `wrote audit report` for the fresh run. Open `.venv/report.html` at **Rejected attempt**. Older checkpoint counts can differ: current portable checks include `external_truth.consistent`; the original run database enables additional event checks.

Activate once with `source .venv/bin/activate`, then pick either one-command demo:

- `python scripts/oracle_demo.py` → `checks: 29/29 passed`, `RECEIPT VERIFIED`. **Fixture:** reformatted demo extract, not a real ledger.
- `python scripts/online_demo.py` → `Receipt verification: PASS`. **Scripted loopback HTTP**, no real model call.

## What passed?

`same-snapshot` means SQL and a Python row walk agree on the same data and metric definition. Both methods have the same author and can share a mistake. March has `external_truth: false`: agreement cannot establish completeness or which KPI finance intended. `external_truth: true` binds an operator-supplied oracle or control total; its independence depends on the operator.

**Bundles contain the full raw snapshot, including customer IDs**, even for filtered questions. Share only with authorized reviewers.
