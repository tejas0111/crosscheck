# Crosscheck diagrams and measurements

A claim needs two calculations. Follow the [execution paths](#execution-paths),
[decision rules](#decision-rules) and [receipt checks](#receipt-checks), or jump to
[workspace paths](#workspace-paths), [online evidence](#online-evidence) or
[benchmark charts](#benchmark-charts). The diagrams describe revision `50abd56`.

## Execution paths

The [orchestrator](../src/crosscheck/orchestrator.py) runs one protocol per claim.
The Analyst proposes SQL. The Verifier computes a second value independently of
that SQL. Independence refers to the calculation: both methods can use the same
warehouse. [DuckDB](DUCKDB.md) and [PostgreSQL](POSTGRES.md) can push built-in
recomputations into the engine. SQLite and custom independent row walks use Python.
The event store is separate from the SQL sandbox. See the [module map](ARCHITECTURE.md)
and [MCP interface](mcp.md).

[Open rendered SVG](../web/assets/diagrams/system.svg) · [Mermaid source](diagrams/system.mmd)

```mermaid
flowchart TB
  accTitle: Crosscheck execution paths
  accDescr: CLI, API and MCP share an orchestrator. Two methods produce evidence; the protocol controls receipt issuance.
  UI[Web console] --> API[FastAPI / SSE]
  CLI[CLI] & API & MCP[MCP / stdio] --> O([Orchestrator · budgets and protocol])
  O --> G{Snapshot integrity}
  G -->|invalid| F([Escalate before calculations])
  G -->|pass| P[Planner] --> A[Analyst]
  G -->|pass| V[Verifier]
  O -->|dispute| J[Adjudicator]
  J -. retry guidance .-> A
  A --> S[Read-only SQL sandbox]
  V --> R[Independent recompute]
  S --> B[(DuckDB · SQLite · PostgreSQL)]
  R -->|built-in pushdown| B
  R --> W[Python row walk]
  B & W --> H[Hashed result artifacts]
  O --> E[(SQLite event store)]
  E -->|event digest| T[Receipt seal · optional Ed25519 signer]
  H -->|on acceptance| T
  classDef core fill:#143348,stroke:#143348,color:#fff
  classDef proof fill:#d9f6eb,stroke:#14745b,color:#084c3d
  class O core
  style F fill:#fff0d9,stroke:#a45316,color:#763707
  class H,T proof
```

## Decision rules

Agreement is a condition, not an `AGREED` state. Only `CHALLENGING` can enter
`ACCEPTED`. The [protocol](../src/crosscheck/protocol.py) requires two artifacts,
different methods and values within tolerance. The orchestrator also checks that
SQL derives the answer from the data. An adjudicator can request a new attempt,
never approve an answer directly. The [default retry limit](../src/crosscheck/config.py)
is two. This view follows decisions about a claim; it omits technical `FAILED`
exits and early refusals.

[Open rendered SVG](../web/assets/diagrams/protocol.svg) · [Mermaid source](diagrams/protocol.mmd)

```mermaid
flowchart TB
  accTitle: The challenge is the only route to acceptance
  accDescr: A dispute requires adjudication. A retry proposes a fresh claim. Exhaustion or an unactionable ruling escalates without an answer.
  Q([CREATED · question]) --> P[PLANNING · define metric and scope]
  P --> A[PROPOSING · SQL claim]
  A --> X[EXECUTING · bind tool result]
  X --> C{CHALLENGING · independent check}
  C -->|agree and guards pass| Y[ACCEPTED]
  Y -->|seal receipt| K([COMPLETED])
  C -->|values differ| D[DISPUTED]
  D --> J{ADJUDICATING}
  J -->|actionable and retries left| R[RETRYING]
  R --> A
  J -->|no fix or no retries| E([ESCALATED · no answer])
  C -->|derivation refused| E
  B[Budget exhausted during active work] -.-> E
  classDef proof fill:#d9f6eb,stroke:#14745b,color:#084c3d
  classDef stop fill:#fff0d9,stroke:#a45316,color:#763707
  class Y,K proof
  class D,E stop
```

## Receipt checks

The [receipt](../src/crosscheck/models.py) binds the calculation steps to the data
and event digest. A checksum detects changes against a known seal; an Ed25519
signature authenticates the issuer when checked against a trusted key. Local
receipts can be unsigned.

The [bundle](../src/crosscheck/bundle.py) carries a digest, **not the event log**.
Portable [verification](../src/crosscheck/receipts.py) replays accepted and recorded
rejected calculations using the saved data. Add `--db path/to/run.db` with the
original database to check the log. Neither path judges the quality of a critique.
See the [demo verification notes](demo/NOTES.md) and [reproduction steps](REPRODUCE.md).

[Open rendered SVG](../web/assets/diagrams/receipt.svg) · [Mermaid source](diagrams/receipt.mmd)

```mermaid
flowchart TB
  accTitle: What a receipt proves with and without the original database
  accDescr: Portable verification replays calculations. Database verification adds event and stored receipt checks.
  A[SQL and recompute artifacts] -->|SHA-256| R[Receipt · steps, policy and answer]
  S[(CSV snapshot)] -->|dataset hash| R
  E[(Hash-chained events)] -->|substantive event digest| R
  R --> H[Seal receipt checksum]
  H -->|issuer key configured| K[Sign with Ed25519]
  H -->|no key| U[Unsigned receipt]
  K & U --> B[Bundle · receipt and snapshot]
  B --> V[Offline verify · seal, data and signature if present]
  V --> M[Replay calculations and check answer]
  M -->|add --db| D[Check chain, digest, stored hash, mode and tolerance]
  E -->|original database| D
  classDef proof fill:#d9f6eb,stroke:#14745b,color:#084c3d
  classDef core fill:#143348,stroke:#143348,color:#fff
  class B core
  class M,D proof
```

## Workspace paths

Each API process has one [configured workspace](../src/crosscheck/config.py).
`east` and `west` illustrate two configurations, not per-token routing. The paths
below are relative to the configured SQLite location and runtime root. Namespacing
local files does not partition an external PostgreSQL database.

The east branch expands one run. The [integrity gate](../src/crosscheck/integrity.py)
checks known primary keys and parent references, skipping absent optional ID columns.
The orchestrator records the checks and any error in `run.created`. A duplicate
order ID or an item referencing a missing order escalates the run before either
method executes. Only passing datasets are eligible for [archiving](../src/crosscheck/snapshots.py).
[Receipt replay](../src/crosscheck/receipts.py) repeats the structural checks in
addition to checking the dataset hash.

[Open rendered SVG](../web/assets/diagrams/workspace.svg) · [Mermaid source](diagrams/workspace.mmd)

```mermaid
flowchart TB
  accTitle: Workspace paths and historical data
  accDescr: Workspace names scope SQLite and runtime paths. Invalid keys or orphan references stop the run before calculation. Replay checks the saved data again.
  C[CLI --workspace or CROSSCHECK_WORKSPACE] --> W{Validated name}
  W -->|empty| L[Original DB and data paths]
  W -->|example: east| A[Workspace east]
  W -->|example: west| B[Workspace west]
  A --> AE[(crosscheck.db_east)]
  A --> AD[workspaces/east/]
  B --> BE[(crosscheck.db_west)]
  B --> BD[workspaces/west/]
  AD --> F[duckdb/ · local auto-cache]
  AD --> S[snapshots/ · CSV sets by hash]
  X[Dataset at run start] --> G{Known keys and references valid?}
  G -->|pass · archive if writable| S
  G -->|duplicate, missing or orphan ID| F([ESCALATED · no calculation])
  AE --> R[Stored receipt · dataset SHA-256]
  R -->|select version| V[Replay · verify hash and integrity]
  S -->|saved CSVs| V
  classDef proof fill:#d9f6eb,stroke:#14745b,color:#084c3d
  class S,R,V proof
  style F fill:#fff0d9,stroke:#a45316,color:#763707
```

## Online evidence

The [December 30 capture](MODEL_EVIDENCE.md) counts questions, including those
that escalated. It classifies parents by receipt mode, then configuration, then
recorded model calls where needed. An online configuration alone does not prove
a model call. A child contributes no additional question to the denominator.

[Open rendered SVG](../web/assets/diagrams/evidence.svg) · [Mermaid source](diagrams/evidence.mmd)

```mermaid
flowchart TB
  accTitle: From 58 service records to 23 portable replay checks
  accDescr: Excluding 24 child records and nine offline parents leaves 25 online questions. Two escalated and 23 completed.
  S[(58 records · GET /api/runs)] --> F{Top-level ID?}
  F -->|no| X[24 child records excluded]
  F -->|yes| T[34 parent records]
  T --> M{Online classification?}
  M -->|no| Y[9 offline parents excluded]
  M -->|yes| O[25 online questions]
  O --> E[2 escalated · no answer receipt]
  O --> C[23 completed]
  C --> B[Download 23 bundles and extract CSVs]
  B --> V([23 / 23 receipts verified locally])
  classDef core fill:#143348,stroke:#143348,color:#fff
  classDef proof fill:#d9f6eb,stroke:#14745b,color:#084c3d
  classDef stop fill:#fff0d9,stroke:#a45316,color:#763707
  class O core
  class C,V proof
  class E stop
```

![23 of 25 online questions completed; all 23 bundles verified. A separate audit verified 56 stored receipts.](assets/charts/coverage.svg)

The [service audit](checkpoint-11.md) checked **56/56 stored receipts** across
modes on an older deployed build. This is a separate check, not another 56 online
questions. The earlier `model-evidence.json` uses a different selection; the
online charts here use the later [top-level report](MODEL_EVIDENCE.md).

### Observed online duration

![Including all parts, completed questions had a 69.518-second median versus 56.000 seconds for all outcomes. Both p95s were 255.138 seconds.](assets/charts/online-duration.svg)

[Recorded durations](MODEL_EVIDENCE.md#observed-online-run-duration-recorded-uncontrolled)
start at parent creation and include the last child or aggregate result. The two
escalations took 27.400 and 41.173 seconds, lowering the all-outcome median.
This small sample includes network and provider delays. The [42.1 runs/s
concurrency result](BENCHMARK.md) measures offline policy only.

## Benchmark charts

These are **two separate measurements** of synthetic 50,000-order workloads.
Compare bars within a panel: each starts at zero and the time scales differ.
Dates on these charts identify the repository snapshot, not benchmark execution dates.

### Local execution

![SQLite: 31,131 ms and 457 MB. DuckDB: 3,128 ms and 338 MB.](assets/charts/local-backends.svg)

Both backends returned **$7,012,448.57** for Q3 enterprise net revenue.
[Raw results](benchmark-latest.json) provide fractional values, rounded here to
match the [DuckDB table](DUCKDB.md). The [scale sweep](SCALE.md) times a separate
SQLite path and excludes subsequent receipt replay.

### Three backends

![SQLite: 18,400 ms and 478 MB. PostgreSQL: 17,467 ms and 264 MB. DuckDB: 2,175 ms and 304 MB.](assets/charts/three-backends.svg)

In the [three-backend run](POSTGRES.md), DuckDB finished fastest and PostgreSQL
had the lowest Python process peak RSS. That RSS excludes the database server.
The benchmark used a local test cluster with `fsync=off` and unlogged challenge tables.

### Test and protocol counts

![1,288 tests collected, 133 mutations apply and compile, 12 run states, 10 explicit transition checks.](assets/charts/protocol-counts.svg)

The [test count](../README.md#testing-and-quality) is collection, not a pass rate.
[`scripts/mutate.py --check`](../scripts/mutate.py) checks application and compilation,
not how many mutations the suite detects. [Protocol counts](../src/crosscheck/protocol.py)
refer to keys in `ALLOWED` and explicit `raise ProtocolViolation` sites in `transition`,
not a count of independent guarantees.

## Rendering

The `.mmd` files are canonical. GitHub renders the matching fences above.
Mermaid CLI 11.12.0 rendered all five diagram SVGs using [this theme](diagrams/theme.json)
and Chromium. To refresh a diagram from the repository root, update its fence and run:

```sh
name=system
npx --yes @mermaid-js/mermaid-cli@11.12.0 -i "docs/diagrams/$name.mmd" \
  -c docs/diagrams/theme.json -w 1600 --svgId "$name" \
  -o "web/assets/diagrams/$name.svg"
```

The five charts are static SVGs generated with Python from the linked tables,
JSON and counts. No diagrams were drawn by hand.
