# Scale

What the protocol costs as the warehouse grows. Measured with
`scripts/scale.py` on this sandbox (4 vCPU, 8 GB, offline policy - no model
key), one full disputed run per size (propose, challenge, dispute, ruling,
retry, accept).

| orders | rows | run (ms) | peak RSS (MB) | status |
| ---: | ---: | ---: | ---: | --- |
| 620 | 2,298 | 35 | 40 | COMPLETED |
| 5,000 | 18,759 | 292 | 62 | COMPLETED |
| 20,000 | 75,441 | 1,334 | 133 | COMPLETED |
| 50,000 | 188,656 | 3,663 | 274 | COMPLETED |

## How to read it

- Cost is close to linear in rows: roughly 0.07 ms per order, and peak RSS grows
  by about 1.2 KB per row, on one core.
- 50,000 orders (188,656 rows) complete in about 3.7 seconds with a 274 MB peak.
  The 620-order demo is 35 ms and 40 MB.
- These numbers include the **challenge copies**: one value-moves probe at
  proposal and one independently bound challenge copy at acceptance plus one at
  receipt verification. Each uses a fresh 64-bit random seed and doubles the
  dataset so no legitimate aggregate is falsely rejected and no canned literal
  can be certified. Before these probes the same 50k-order run took 2.1 s /
  164 MB; the derivation guarantee costs roughly 1.7x time and 1.7x memory.
- These numbers are the **offline policy**. A model-backed run adds the
  model's own latency and cost, which this environment cannot measure.
- Memory is dominated by holding the whole dataset in Python and copying it
  into an in-memory SQLite database per run, plus one doubled challenge copy at
  a time. A real warehouse deployment would push the query down and stream
  results instead of loading everything - that is the documented next step,
  not something this repo does.
- Peak RSS is for the process, so it includes the dataset build at each size.

Regenerate with `.venv/bin/python scripts/scale.py`; the numbers move with the
machine.
