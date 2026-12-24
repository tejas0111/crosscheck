# Scale

What the protocol costs as the warehouse grows. Measured with
`scripts/scale.py` on this sandbox (4 vCPU, 8 GB, offline policy - no model
key), one full disputed run per size (propose, challenge, dispute, ruling,
retry, accept).

| orders | rows | run (ms) | peak RSS (MB) | status |
| ---: | ---: | ---: | ---: | --- |
| 620 | 2,298 | 84 | 42 | COMPLETED |
| 5,000 | 18,759 | 601 | 72 | COMPLETED |
| 20,000 | 75,441 | 2,458 | 170 | COMPLETED |
| 50,000 | 188,656 | 6,520 | 369 | COMPLETED |

## How to read it

- Cost is close to linear in rows: roughly 0.13 ms per order, and peak RSS grows
  by about 1.7 KB per row, on one core.
- 50,000 orders (188,656 rows) complete in about 6.5 seconds with a 369 MB peak.
  The 620-order demo is 84 ms and 42 MB.
- These numbers include the **challenge copies**: two value-moves probes at
  proposal and one independently bound challenge copy at acceptance plus one at
  receipt verification. Each draws a fresh 64-bit seed, a random 2-3x row
  multiplication, a random numeric scale, and collision-free unmarked entity
  keys so no legitimate aggregate is falsely rejected and no canned query can
  fingerprint the challenge by a marker substring or a fixed row count. Before
  these probes the same 50k-order run took 2.1 s / 164 MB; the derivation
  guarantee currently costs roughly 3x time and 2.2x memory.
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
