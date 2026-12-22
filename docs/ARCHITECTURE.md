# Architecture - Crosscheck

The design goal is a system where **a model can be wrong without the system being wrong**.
Intelligence lives in agents; correctness lives in the protocol and the artifacts.

## 1. System overview

```mermaid
flowchart LR
  subgraph Client
    UI["Web console<br/>(vanilla ES modules)"]
  end

  subgraph API["FastAPI (uvicorn)"]
    REST["REST<br/>/runs /runs/{id} /receipt"]
    SSE["SSE stream<br/>/runs/{id}/events"]
  end

  subgraph Core["Orchestration core"]
    ORCH["Orchestrator<br/>(run loop, budget, retries)"]
    PROTO["Protocol<br/>(state machine + invariants)"]
    EV["Event store<br/>(append-only, hash-chained)"]
  end

  subgraph Agents["Agent roles"]
    PL["Planner"]
    AN["Analyst"]
    VE["Verifier"]
    AD["Adjudicator"]
  end

  subgraph Tools["Tool layer (sandboxed)"]
    SQL["SQL tool<br/>read-only, limits, allowlist"]
    REC["Independent recompute<br/>row-level Python"]
    REG["Tool registry<br/>permissions + audit"]
  end

  subgraph Data
    DB[("SQLite<br/>runs / events / artifacts / claims")]
    ART["Artifact store<br/>content-addressed JSON"]
    DS["Dataset<br/>(CSV -> tables)"]
  end

  MG["Model gateway<br/>OpenAI-compatible | offline policy"]

  UI --> REST
  UI --> SSE
  REST --> ORCH
  ORCH --> PROTO
  ORCH --> Agents
  PL --> MG
  AN --> MG
  VE --> MG
  AD --> MG
  AN --> REG
  VE --> REG
  REG --> SQL
  REG --> REC
  SQL --> DS
  REC --> DS
  PROTO --> EV
  EV --> DB
  ORCH --> ART
  ART --> DB
  SSE --> EV
  REST --> DB
```

## 2. Core flow (sequence)

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant A as API
  participant O as Orchestrator
  participant P as Protocol
  participant PL as Planner
  participant AN as Analyst
  participant T as SQL tool
  participant VE as Verifier
  participant R as Recompute tool
  participant AD as Adjudicator

  U->>A: POST /runs {question, dataset}
  A->>O: start(run)
  O->>P: transition(CREATED -> PLANNING)
  O->>PL: plan(question)
  PL-->>O: Plan{sub_questions, success_criteria}
  O->>P: transition(PLANNING -> PROPOSING)
  loop attempt <= max_retries
    O->>AN: propose(sub_question, critique?)
    AN-->>O: Claim{value, method: sql, query}
    O->>T: execute(query) [read-only, row/time limits]
    T-->>O: Artifact{rows, columns, sha256}
    O->>P: transition(PROPOSED -> CHALLENGING)
    O->>VE: challenge(claim, artifact)
    VE-->>O: Challenge{value, method: recompute, agrees}
    O->>R: recompute(question)
    R-->>O: Artifact{value, sha256}
    alt agrees
      O->>P: ACCEPTED
    else disagrees
      O->>P: DISPUTED
      O->>AD: adjudicate(claim, challenge)
      AD-->>O: Ruling{culprit, critique}
      O->>P: ADJUDICATED -> RETRY
    end
  end
  O->>P: ACCEPTED | ESCALATED -> COMPLETED
  O->>A: Receipt{answer, chain, hash}
  A-->>U: SSE events + final receipt
```

## 3. Protocol state machine

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> PLANNING
  PLANNING --> PROPOSING
  PROPOSING --> EXECUTING
  EXECUTING --> CHALLENGING
  CHALLENGING --> ACCEPTED : values agree
  CHALLENGING --> DISPUTED : values disagree
  DISPUTED --> ADJUDICATING
  ADJUDICATING --> RETRYING : critique issued, budget left
  ADJUDICATING --> ESCALATED : no budget / unresolved
  RETRYING --> PROPOSING
  ACCEPTED --> COMPLETED
  ESCALATED --> COMPLETED
  COMPLETED --> [*]
```

**Invariants enforced on every transition** (violation raises and the run fails loudly):

1. A claim cannot be `ACCEPTED` unless a challenge artifact exists.
2. A verifier's method must differ from the analyst's method (`sql` != `recompute`).
3. An `ESCALATED` run may never publish a numeric answer.
4. Retries may not exceed `max_retries` or the token/time budget.
5. Every event hash chains to its predecessor; a broken chain invalidates the run.

## 4. Data model

```mermaid
erDiagram
  RUNS ||--o{ EVENTS : emits
  RUNS ||--o{ CLAIMS : contains
  RUNS ||--o| RECEIPTS : produces
  CLAIMS ||--o| ARTIFACTS : cites
  RUNS {
    string id PK
    string question
    string dataset
    string status
    json config
    datetime created_at
  }
  EVENTS {
    int seq PK
    string run_id FK
    string type
    string actor
    json payload
    string prev_hash
    string hash
  }
  CLAIMS {
    string id PK
    string run_id FK
    int attempt
    string role
    string method
    string text
    string artifact_id FK
    string verdict
  }
  ARTIFACTS {
    string id PK
    string run_id FK
    string kind
    string sha256
    json content
  }
  RECEIPTS {
    string run_id PK
    json body
    string receipt_hash
  }
```

The **event log is the source of truth**. Run state, claims and the receipt are projections
that can be rebuilt by replaying events - which is what makes crash-resume (`crosscheck resume
<run>`) and replay/fork possible.

## 5. Trust boundaries and guardrails

| Boundary | Control |
| --- | --- |
| Model -> system | JSON-schema validation; invalid output is rejected and retried with the validation error, never coerced |
| Agent -> database | Read-only SQLite connection, statement allowlist (`SELECT`/`WITH` only), row and time limits, no attachments |
| Agent -> filesystem | No filesystem tool in v1; SQL runs against an in-memory copy of the dataset |
| Data -> model | Dataset cells are untrusted text; injection patterns are flagged and escaped in prompts, never executed as instructions |
| Run -> wallet | Per-run budget (model calls, tool calls, wall clock) with a circuit breaker |
| Run -> truth | Acceptance requires an independent method; otherwise the run escalates without an answer |
| Published answer | Hash-chained receipt, re-verified by `crosscheck verify` |

## 6. Deployment

```mermaid
flowchart TB
  subgraph Judge machine
    B["Browser"]
  end
  subgraph Docker["docker compose"]
    APP["crosscheck app<br/>uvicorn :8000"]
    VOL[("volume<br/>crosscheck.db")]
  end
  B -->|HTTP 8000| APP
  APP --> VOL
  subgraph Optional["Optional public URL"]
    PORT["instabox-port publish 8000"]
  end
  APP -.-> PORT
```

- One image, one service, SQLite on a mounted volume. No external services required.
- Optional `CROSSCHECK_MODEL_BASE_URL` / `CROSSCHECK_MODEL_API_KEY` switch the model gateway to
  any OpenAI-compatible endpoint (including Adaption Labs-style infrastructure when available).
- A static replay of a real run ships with the docs, so the story works even without a backend.
