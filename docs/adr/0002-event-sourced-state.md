# 0002 - The event log is the source of truth

- **Status:** accepted
- **Date:** 2026-12-22

## Context

An agent run is long, non-deterministic and expensive. When it goes wrong we need to know
exactly what happened, and when a process dies we need to continue rather than start over.
Mutable run rows cannot answer either question: they only hold the latest state.

## Decision

Every step is appended to an append-only SQLite table as a hash-chained event:

```
hash = sha256(canonical({run_id, seq, type, actor, payload, prev_hash, ts}))
```

Run status, claims, artifacts and the receipt are projections written alongside the events.
`verify_chain(run_id)` recomputes every hash. Resume reads the completed parts of the current
attempt from the log and only executes what is missing.

## Consequences

- Tampering is detectable (a changed payload breaks every later hash).
- A receipt can include a digest of the evidential events.
- Resume is possible without a separate workflow engine.
- The log grows; a production deployment would add retention/compaction. The demo DB is
  small and the API exposes runs by id.

## Alternatives considered

- **Mutable run rows only** - rejected: no replay, no tamper evidence.
- **A durable workflow engine (Temporal/Inngest)** - excellent for production, but it hides
  the orchestration the rubric wants to see, and adds an external service to a hackathon demo.
- **Plain text logs** - rejected: not machine-replayable.
