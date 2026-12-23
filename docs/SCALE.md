# Scale

What the protocol costs as the warehouse grows. Measured with
`scripts/scale.py` on this sandbox (4 vCPU, 8 GB, offline policy - no model
key), one full disputed run per size (propose, challenge, dispute, ruling,
retry, accept).

| orders | rows | run (ms) | peak RSS (MB) | status |
| ---: | ---: | ---: | ---: | --- |
| 620 | 2,298 | 16 | 43 | COMPLETED |
| 5,000 | 18,759 | 237 | 52 | COMPLETED |
| 20,000 | 75,441 | 728 | 84 | COMPLETED |
| 50,000 | 188,656 | 2,094 | 164 | COMPLETED |

## How to read it

- Cost is close to linear in rows: roughly 0.04 ms per order, and peak RSS grows
  by about 0.9 KB per row, on one core.
- 50,000 orders (188,656 rows) still complete in about two seconds with a
  164 MB peak. The 620-order demo is 16 ms and 43 MB.
- These numbers are the **offline policy**. A model-backed run adds the
  model's own latency and cost, which this environment cannot measure.
- Memory is dominated by holding the whole dataset in Python and copying it
  into an in-memory SQLite database per run. A real warehouse deployment would
  push the query down and stream results instead of loading everything - that
  is the documented next step, not something this repo does.
- Peak RSS is for the process, so it includes the dataset build at each size.

Regenerate with `.venv/bin/python scripts/scale.py`; the numbers move with the
machine.
