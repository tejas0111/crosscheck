# Architecture - Crosscheck

The design goal is a system where **a model can be wrong without the system being wrong**.
Intelligence lives in agents; correctness lives in the protocol and the artifacts.

## 1. System overview

```mermaid
flowchart LR
  subgraph Client
    UI["Web console<br/>(vanilla ES modules)"]
    MCP["MCP clients<br/>(other agents)"]
    SDK["Python SDK"]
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
    REG["Toolbox<br/>dataset + SQL sandbox + budget"]
  end

  subgraph Data
    DB[("SQLite<br/>runs / events / artifacts / claims")]
    ART["Artifact store<br/>content-addressed JSON"]
    WH["Dataset warehouse<br/>(seed + validated uploads)"]
    DS["Dataset<br/>(CSV -> tables)"]
    WH --> DS
  end

  MG["Model gateway<br/>OpenAI-compatible | offline policy"]

  UI --> REST
  UI --> SSE
  MCP --> REST
  SDK --> REST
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

## 1b. Module map

| Module | Responsibility | Covered by |
| --- | --- | --- |
| `protocol.py` | legal states and invariants | `test_protocol.py` |
| `orchestrator.py` | run loop, budgets, retries, adjudication, resume | `test_e2e.py` |
| `events.py`, `store.py` | hash-chained event log and its projections | `test_events.py` |
| `models.py` | typed contracts (claims, artifacts, verdicts, receipts, refusal records) | `test_refusal_record.py` |
| `metrics.py` | routes a dataset to a metric pack by its tables | `test_metrics.py` |
| `agents/` | four roles, schema validation, one repair, offline policies | `test_agents.py`, `test_llm_path.py` |
| `tools/sql.py` | read-only SQL sandbox with row and time limits | `test_tools.py` |
| `tools/recompute.py` | independent methods: revenue, order count, AOV, refund rate, MRR | `test_tools.py`, `test_refund_rate.py` |
| `llm/` | model gateway (OpenAI-compatible) and prompt templates | `test_llm_path.py` |
| `warehouse.py` | dataset registry and validated CSV uploads | `test_api.py` |
| `receipts.py` | sealed receipt and re-verification | `test_e2e.py` |
| `refusals.py` | signed refusal records for escalated runs | `test_refusal_record.py` |
| `bundle.py` | self-contained verification bundles (receipt, data, contract, oracle) | `test_metric_contracts_api.py` |
| `oracle_config.py` | runtime operator oracle selection and reload | `test_runtime_oracle.py` |
| `training.py` | disputes become provenance-carrying training data | `test_training.py` |
| `api/` | HTTP, SSE and governance middleware | `test_api.py` |
| `client.py` | Python SDK | `test_client.py` |
| `mcp.py` | MCP server over stdio | `test_mcp.py` |
| `cli.py` | `run`, `verify`, `serve`, `resume`, `list`, `show`, `export-training`, `mcp` | - |

## 2. Core flow (sequence)

For `Compare <metric> for A and B in Q3` (also `between A and B` or `for A vs B`), the planner verifies two segments independently, sharing the quarter, optional year and region/status filters; both receipts are required for `comparison.computed`.

For `monthly trend of net revenue in 2026`, the planner verifies each calendar month separately. Only after all 12 receipts are available does the first run record `series.computed`, linking each point to its receipt and reporting the January-to-December change. Percentage change is undefined when January is zero.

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
  O->>PL: plan(question) [metric pack chosen from the dataset's tables]
  PL-->>O: Plan{sub_questions, success_criteria}
  O->>P: transition(PLANNING -> PROPOSING)
  loop attempt <= max_retries
    O->>AN: propose(sub_question, critique?)
    AN-->>O: Claim{value, method: sql, query}
    O->>T: execute(query) [read-only, row/time limits]
    T-->>O: Artifact{rows, columns, sha256}
    O->>P: transition(EXECUTING -> CHALLENGING)
    O->>VE: challenge(claim, artifact)
    VE-->>O: Challenge{value, method: recompute, agrees}
    O->>R: recompute(question)
    R-->>O: Artifact{value, sha256}
    alt agrees and derivation challenge passes
      O->>P: ACCEPTED -> COMPLETED
    else disagrees
      O->>P: DISPUTED
      O->>AD: adjudicate(claim, challenge)
      AD-->>O: Ruling{culprit, critique}
      O->>P: ADJUDICATING -> RETRYING
    end
  end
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
  ESCALATED --> [*] : no answer is published
  COMPLETED --> [*]
```

Adjudication runs **only after a disagreement**: if the two methods agree, the run is
accepted without a third check. The adjudicator's own recomputation is therefore a
dispute tool, not an acceptance gate.

**Invariants enforced on every transition** (violation raises and the run fails loudly):

1. A claim cannot be `ACCEPTED` unless a challenge artifact exists.
2. A verifier's method must differ from the analyst's method - and the method is
   derived from the artifact kind (SQL result vs recompute result), never from what an
   agent says it used (`sql` != `recompute`).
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

A run that refuses to publish has no `RECEIPTS` row. Its refusal lives in the event log
(`run.escalated`) and is materialized on demand as a signed **refusal record**
(`GET /api/runs/{id}/refusal`; `crosscheck verify refusal.json`). The record binds the run
id, question, dataset hash, reason, attempts, verdicts and the substantive event-chain
hash under the same seal and issuer key as receipts, and never carries an answer or a
confidence value.

## 5. Trust boundaries and guardrails

| Boundary | Control |
| --- | --- |
| Model -> system | JSON-schema validation; invalid output is rejected and retried with the validation error, never coerced |
| Agent -> database | Read-only SQLite connection, statement allowlist (`SELECT`/`WITH` only), row and time limits, no attachments |
| Agent -> filesystem | No filesystem tool in v1; SQL runs against an in-memory copy of the dataset |
| Data -> model | Dataset cells are untrusted text, labelled as data in every prompt and never executed as instructions; agents have no network or filesystem tool |
| Run -> budget | Per-run budget (model calls, tool calls, wall clock) with a circuit breaker |
| Run -> truth | Acceptance requires an independent method and agreement under the configured absolute/relative tolerance policy (sealed in receipts); otherwise the run escalates without an answer |
| Published answer | Hash-chained receipt, re-verified by `crosscheck verify` |

`integrity.py` checks the bound rows on upload, run creation, active resume and
receipt replay. `run.created.integrity_checks` lists applied constraints;
`run.escalated` gives counts and up to three example IDs per violation. Replay
includes integrity in the existing `dataset` check and stops on structural failure.

- Unique, nonblank IDs when present: `orders.order_id`, `order_items.item_id`,
  `refunds.refund_id`, `customers.customer_id`, `products.product_id`,
  `accounts.account_id`, `subscriptions.subscription_id`, `users.user_id`,
  `tickets.ticket_id` and `ticket_events.event_id`.
- Same-name references: items and refunds to orders, orders to customers, items
  to products, subscriptions and users to accounts, and ticket events to tickets.
  Child references may repeat. Checks compare IDs as strings.
- The gate skips absent tables and optional key columns. It does not infer arbitrary
  custom relationships, prove source completeness or lock a live database.

## 6. Deployment

```mermaid
flowchart TB
  subgraph Independent verifier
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
