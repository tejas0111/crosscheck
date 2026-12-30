# Security

## Reporting

Please do not open a public issue for a vulnerability. Email the maintainer (see
`pyproject.toml`) with a description, a reproduction, and the impact you believe it has.
You will get an acknowledgement within 72 hours.

## Threat model

Crosscheck runs untrusted text through a multi-agent pipeline and executes SQL that a
model wrote. The assets worth protecting are the host, the dataset, and the integrity of a
published answer.

| Threat | Mitigation |
| --- | --- |
| Malicious SQL from a model (`DROP`, `ATTACH`, writes) | Read-only in-memory DB per run, `SELECT`/`WITH` allowlist, keyword denylist, `PRAGMA query_only`, extension loading disabled |
| Denial of service by a runaway query | Progress-handler time limit, row cap, per-run tool budget |
| Prompt injection hidden in dataset values | Dataset text is labelled untrusted in every prompt; agents have no filesystem or network tool; SQL results are data, not instructions |
| Model returns malformed or hostile JSON | Strict pydantic validation, one repair attempt, otherwise the run fails |
| Model lies about a computed number | The artifact is authoritative: a mismatch is corrected by the protocol, and the verifier's value always comes from its own artifact |
| Silent agreement between two copies of the same mistake | The verifier's method must differ from the analyst's (protocol invariant) |
| Tampered run history | Hash-chained event log with `verify_chain` |
| Same-dataset circularity (SQL and recompute reading one extract) | `CROSSCHECK_ORACLE_DATASET` loads a separately extracted dataset (CSV dir/file or SQLite); before acceptance, the answer must agree with the independent row-level recompute over that oracle, the oracle's `sha256` is sealed in the receipt (`oracle_sha256`), and `verify_receipt` (CLI, API, MCP) enforces `oracle.present` and `oracle.source-agrees`. An unavailable or disagreeing oracle fails closed; `CROSSCHECK_ORACLE_PG_DSN` points the oracle at a **separate PostgreSQL database** (independently extracted ledger/warehouse) whose canonical recompute is checked at acceptance and in `verify_receipt`; `CROSSCHECK_REQUIRE_ORACLE=1` makes either oracle mandatory by policy. Receipts now seal `assurance` (`same-snapshot` vs `independent-source`) so an auditor can distinguish same-extract recomputation from source-independent verification; `scripts/verify.sh` exercises the external-oracle path with a clearly labelled reformatted demo fixture (not an external GL) |
| Ambiguous business definition | Every receipt seals a versioned `definition` (e.g. `revenue:booked-all-statuses-v1`) and `verify_receipt` checks it against the metric's declared definition. Setting `CROSSCHECK_APPROVED_DEFINITIONS` pins the exact definitions the dataset owner has signed off on; verification then fails any receipt outside that set. `CROSSCHECK_RECONCILIATION` (and runtime `POST /api/reconciliation/totals` / console control totals) accepts operator-supplied reconciliation/GL control totals keyed by `dataset_sha256`, `metric` and `filters` (the shipped demo fixture is labelled synthetic): on a match, acceptance escalates if the answer disagrees and `verify_receipt` enforces `reconciliation.external` (CLI, API, MCP). Without operator-supplied totals, a shared *wrong* definition still passes both methods |
| Historic receipt after the warehouse changes | Every run writes an idempotent, content-addressed CSV snapshot under `var/snapshots/<dataset_sha256>/`; `crosscheck verify` falls back to that snapshot when the current dataset hash differs, so accepted receipts remain re-runnable. Unreferenced snapshots are pruned to the newest 10, but every snapshot hash referenced by a sealed receipt is protected permanently - disk growth is therefore linear in distinct recorded dataset versions, and long-lived deployments should relocate `var/snapshots/` to WORM/object storage |
| Tampered receipt | Content hash + re-execution of every step, plus binding of the sealed question to its metric/filters and of `model_mode` to the event log's fallback history. The hash is a checksum, not a signature - a determined forger can recompute it, so re-execution is the actual control. With `CROSSCHECK_RECEIPT_KEY` set, receipts are signed over the hash: an Ed25519 private key gives a signature anyone with the public key can verify (the `signing` extra), anything else is HMAC-SHA256 - symmetric, proving key possession rather than identity |
| Proxy-deployed rate limiting | The in-process limiter keys on the direct peer IP by default and evicts idle keys after 5 windows; set `CROSSCHECK_TRUST_PROXY=1` only behind a reverse proxy that overwrites `X-Forwarded-For`, so clients cannot spoof separate budgets |
| Open API port | Set `CROSSCHECK_API_TOKEN`: every `/api` route then requires `Authorization: Bearer` (health excepted; the SSE stream may use `?token=` because EventSource cannot set headers). Without a token, dataset mutations are denied by default — a public demo cannot have its datasets deleted, even behind a localhost reverse proxy. `CROSSCHECK_READ_TOKEN` adds a scoped read-only role (GET + `/api/runs/{id}/verify` only; starting runs, resuming and dataset mutations return 403). Local development can opt in with `CROSSCHECK_ALLOW_LOCAL_DATASETS=1`. Set `CROSSCHECK_ACTOR` to seal an operator
identity into the hash-chained `run.created` event (and therefore `events_hash`)
for audit attribution |
| A canned SQL literal wearing a table name | `uses_dataset` uses SQLite's authorizer on `EXPLAIN`, not a text search; every accepted SQL step must also match the independent recomputation on two independently secret-seeded challenge copies at proposal plus a fresh copy at acceptance and at receipt verification. Each copy draws a random 2-3x row multiplication, random numeric scaling and collision-free unmarked entity keys, so a canned query cannot fingerprint the challenge by a marker substring or a fixed row count and cannot pass the independent-recompute binding without actually deriving the answer. Because black-box perturbation alone cannot defeat a white-box query that derives the answer only on challenge copies, accepted SQL is also statically rejected when a `CASE ... THEN/ELSE` or `IIF` result branch contains an answer-scale numeric literal (>= 10, including scientific notation and split integer+decimal arithmetic). Ordinary numeric constants in predicates, `BETWEEN`/`IN` lists, `LIMIT`, type declarations and unit-scale arithmetic remain allowed; those queries are bound by the derivation probes instead |
| Secret leakage | Keys live in env only, are never logged, and are excluded from events and artifacts |
| Cross-workspace data bleed | Set `CROSSCHECK_WORKSPACE` (validated `[A-Za-z0-9_-]{1,64}`) or use CLI `--workspace` to namespace the SQLite file (`<db>_<workspace>`) and runtime state under `<CROSSCHECK_DATA_DIR>/workspaces/<workspace>/` (uploaded datasets, snapshots, DuckDB cache, saved contracts, runtime control totals, oracle selection). Invalid names with separators/`..`/control characters are rejected. One API process serves one configured workspace; optional tokens/dataset scopes are not per-workspace tenants, and seed/env-configured inputs plus the in-process custom metric registry remain shared |

## Supported versions

The latest release on `main` receives security fixes.
