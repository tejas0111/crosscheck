# Crosscheck threat model

**A verified receipt supports a computation on identified data.** It does not, by
itself, establish who issued it, whether the data is complete, or whether the
metric answers the business question. For example, SQL and a row-by-row walk can
agree perfectly on booked orders when Finance wanted settled payments.

This model covers one operator-controlled deployment at revision `e782d30`.
Source references are relative to [src/crosscheck](../src/crosscheck/); test
references point into [tests](../tests/) and identify regression cases, not an
independent security audit. See [Architecture](ARCHITECTURE.md) for the run loop
and [Security](../SECURITY.md) for private reporting.

## Assets and trust boundaries

Protect **confidentiality** of source rows, questions, results, oracle extracts,
credentials and exports; **integrity** of definitions, controls, artifacts, run
history and issuer keys; and **availability** of the host, warehouse, storage and
model budget. Treat questions, uploads, model responses and third-party receipts
as untrusted, even when the caller is authenticated.

```text
 Browser console / Python SDK                CLI / MCP client (stdio)
          | HTTP requests; SSE to browser            | local OS permissions
 ---------+----------- network boundary -------------|------------------
          v                                          v
   FastAPI: tokens, scopes, limits             Local entry points
          |                                          |
          +------------> Run protocol / verifier <---+
                            |       |       |
       questions, schema,   |       |       +--> Workspace DB: events,
       tool evidence        |       |            artifacts, receipts
 External model <---------->+       |            and state directories
 (optional, untrusted output)       |                     |
                                    v                     v
   Validated uploads / seed --> SQL sandbox + recompute   ZIP --> Recipient
                                    ^
                 Operator controls / optional oracle (separate trust decision)
```

The SDK sends HTTP requests (`client.py:70–85`). The CLI and stdio MCP server
can open local stores directly (`cli.py:86–105`, `mcp.py:76–95,222`); API tokens
do not constrain those processes. Trust the service account, code, database
engines, filesystem, configuration and signing environment. A host administrator
can change both evidence and verifier. Keep independent copies outside that
boundary when the operator is part of the threat model.

## What a verifier can establish

The [protocol](adr/0001-protocol-over-chat.md) compares [tool artifacts](adr/0003-artifacts-are-authoritative.md),
not two agents' assertions. Acceptance requires different methods and agreement
within policy (default absolute tolerance `0.01`, relative `0` basis points).
An escalated run publishes no numeric answer. Review the **metric, filters,
definition, tolerance and dataset hash** before relying on the result
(`protocol.py:139`, `config.py:193–198`, `receipts.py:442–550`).

### If someone edits or re-seals a receipt

```text
 Received receipt                         Evidence to require
 ----------------                         -------------------
 Changed body, original checksum   -->    Seal mismatch: reject
 Changed body, new checksum        -->    Check trusted signature if required
                                          AND replay recorded steps on bound data
                                          AND check intent, agreement and policy
 Stored run available              -->    Also check chain and substantive digest
 Any required check fails          -->    Withhold result; preserve original evidence
 All applicable checks pass        -->    Report only the assurance actually checked
```

- **Replay:** `POST /api/verify` uses available warehouse data without a run log.
  It replays recorded [rejected and accepted steps](adr/0006-receipts-prove-the-correction.md),
  including SQL derivation checks. Recomputing a checksum via `/api/receipts/seal`
  does not sign anything. An internally consistent unsigned receipt can still
  lack authentic provenance (`api/app.py:1068–1112`, `receipts.py:114–162,447–469`,
  `test_verifier.py:77–122`). Treat verification as SQL execution, not JSON viewing.
- **Issuer:** `CROSSCHECK_RECEIPT_KEY` enables signing on issuance. An Ed25519
  private PEM with the `signing` extra allows independent public-key verification;
  a shared HMAC-SHA256 secret gives every verifier signing power. Distribute the
  trusted key independently of the receipt. CLI, API and MCP verification require
  signatures when the setting is populated. Otherwise they can check a supplied
  signature with the bundled public key but accept unsigned evidence subject to
  the other checks (`models.py:262–315`, `receipts.py:431–440`, `cli.py:415–427`,
  `api/app.py:1036–1050`, `mcp.py:189–199`, `test_verifier.py:176–248`).
- **History:** `POST /api/runs/{id}/verify` or `crosscheck verify receipt.json
  --db path/to/run.db` adds local log evidence. Check the [event chain](adr/0002-event-sourced-state.md),
  the receipt's digest of substantive events and model provenance. A portable
  receipt alone cannot demonstrate the entire execution history
  (`events.py:240–270`, `api/app.py:1168–1190`, `cli.py:432–453`, `receipts.py:510–533`).

### Independent method versus independent source

| Evidence | What it adds | What the operator must establish |
| --- | --- | --- |
| `assurance: same-snapshot` | Two methods check the same extract. | The extract is current and complete. Both implementations can share an author, contract or mistaken definition. |
| `assurance: independent-source` | A bound oracle hash and comparison against the oracle. A required but missing oracle or disagreement blocks acceptance. | The source was genuinely extracted independently and covers the same period and population. A reformatted copy of the demo is still the demo. |
| `reconciliation_expected` | A matching operator total can veto acceptance. Replay checks the **sealed value**, not today's ledger or edited configuration. | Preserve the original approval and ledger evidence. A total only applies to its exact dataset hash, metric and filters. |

`external_truth` indicates oracle **or** control-total evidence. A control total
alone can therefore coexist with `same-snapshot`; the flag is not a certification
of source quality. Runtime oracle selection supersedes the environment oracle
for runs and API verification. Supply the corresponding oracle explicitly for
CLI/MCP verification. See `orchestrator.py:255–278,1496–1512,1584–1640`,
`api/app.py:1028–1035`, `reconciliation.py:71–90`, `receipts.py:552–599`,
`test_external_truth.py:81–171` and `test_runtime_oracle.py:55–120`.

## Threats and controls (STRIDE)

| Threat and scenario | Implemented control and evidence | Residual risk or decision |
| --- | --- | --- |
| **Spoofing** — a caller claims another operator's authority | Configured bearer tokens protect `/api/` except health. Named tokens take precedence over legacy tokens. `api/middleware.py:138–160,197–245`; `test_rbac_tokens.py:51–91`. | Possession grants the role. A shared token or configured actor is not proof of a human identity. Without authentication, reads and run submission are open. |
| **Tampering** — forged answer or canned SQL | Replay compares evidence and tests derivation on perturbed data; SQLite checks actual table reads with the authorizer. `tools/sql.py:204–231,321–359`; `test_online_guardrails.py:120,302`. | Finite probes do not prove arbitrary SQL correct. Require issuer evidence separately. |
| **Tampering** — poisoned snapshot, duplicate keys or overwrite | Uploads validate schema and designated unique keys; replacement requires explicit API overwrite. Snapshot reload checks its hash. `warehouse.py:131–179,258–279`; `api/app.py:687–700`; `snapshots.py:69–75`; `test_warehouse.py:399–405`. | Valid rows may still be fabricated or incomplete. Compare with independently controlled source records. |
| **Tampering** — wrong business definition or biased oracle | Verification checks the declared definition and optionally an approved set. Matched controls and oracle disagreement can veto publication. `receipts.py:534–550`; `test_definition_approval.py:18`; `test_reconciliation.py:37`; `test_oracle_source.py:37–64`. | Approval is a verification policy. A single owner supplying both definitions and reference inputs can repeat the same error. |
| **Repudiation** — operator disputes a run or correction | Actor attribution, chain checks and log-bound verification; resume checks the chain. `orchestrator.py:667`; `test_governance.py:12`; `test_chain_enforcement.py:26–59`. | SQLite is not immutable storage. A local actor controlling the history and all trusted copies can replace evidence. |
| **Information disclosure** — leaked stream token or browser data | SSE accepts `?token=` for EventSource clients. CSP defaults to same-origin resources, restricts scripts and connections to self and denies framing. `api/middleware.py:25–36,197–201,311`; `test_api.py:221,501`. | URLs may enter proxy logs. CSP permits inline styles and does not hide data from an authorized browser. The console opens its stream without a token (`web/assets/console.js:619` from repo root). |
| **Information disclosure** — bundle shared as a summary | Download checks run access and packages the receipt, dataset CSVs, report, instructions and applicable contract and oracle CSVs. `api/app.py:834–839,1133–1144`; `bundle.py:205–266`; `test_runtime_oracle.py:86–100`. | A reader can receive source rows. Treat the ZIP as a full data export; authorize recipients for both datasets. A signature provides no confidentiality. |
| **Information disclosure** — sensitive prompts leave the host | The optional gateway sends prompts that can include question, schema, proposal, recompute and SQL results. Offline policy needs no gateway. `llm/prompts.py:73–82,164–194`; `llm/openai_compat.py:35–53`; [offline decision](adr/0004-honest-offline-policy.md). | Provider retention and access are external decisions. Review the endpoint and permitted fields before enabling it. |
| **Denial of service** — oversized uploads, ZIP or expensive parsing | Dataset upload accepts CSV, Parquet or PQ, not ZIP. It reads against a combined 8 MiB file budget and caps each table at 100,000 rows. `api/app.py:701–720`; `warehouse.py:25–26,280–320,438–445`; `test_warehouse.py:69–80`. | Multipart parsing precedes handler checks. File bytes do not bound decoded memory, temporary disk or JSON request size. Enforce whole-body limits upstream. |
| **Denial of service** — stalled model, costly runs or many streams | Per-run budgets, gateway timeout, per-process mutation rate limiter and bounded SSE slots. Online failure defaults to failing closed; `CROSSCHECK_MODEL_FALLBACK=policy` opts into recorded fallback. `budget.py:28–51`; `config.py:166–178`; `api/app.py:949–979`; `orchestrator.py:1429–1439`; `test_model_fallback.py:16–40`; `test_api.py:355,749`. | Limits are not fleet-wide quotas. Bound concurrent work, verification batches, storage and external spend separately. |
| **Elevation of privilege** — prompt injection in data or questions | Prompts label dataset text untrusted; schema validation allows one repair. Intent checks and tool-derived values constrain proposals. `llm/prompts.py:17–21`; `agents/base.py:92–118`; `test_online_guardrails.py:330–336,485`. | Valid JSON can still express a bad interpretation. Review filters and treat generated explanations as untrusted text. |
| **Elevation of privilege** — SQL attempts host or database access | SQLite uses a per-run memory copy, SELECT/WITH checks, disabled extension loading, query-only mode, progress interrupt and result cap. `tools/sql.py:373–443`; `test_tools.py:201–234,309–332`. | In-process controls are not OS isolation. DuckDB disables external access; PostgreSQL uses read-only query transactions (`duckdb_backend.py:55`, `postgres_backend.py:91–104`). Restrict accessible data and database privileges. |
| **Elevation of privilege** — path traversal or cross-workspace access | Uploads take basenames; warehouse validates names and checks runtime paths. Workspace names and store paths are scoped. `api/app.py:704`; `warehouse.py:79–89,336–345`; `config.py:44–118`; `test_warehouse.py:257`; `test_workspace_isolation.py:255–312`. | Namespaces assume trusted filesystem ownership. Shared seeds, environment inputs and the process-global metric registry are outside directory isolation. |

## Deployment checklist

- [ ] **Choose the data boundary.** Use only synthetic or cleared data in a
  disposable review sandbox. `CROSSCHECK_ALLOW_LOCAL_DATASETS=1` without tokens
  enables anonymous changes and the console banner (`api/app.py:286–303`).
  Verify actual volume, log and backup retention; stopping a service is not
  evidence of erasure. Never connect that sandbox to live customer data.
- [ ] **Authenticate before exposure.** Put TLS and access control in front of
  the entire site, including console, streams and exports. Configure
  `CROSSCHECK_TOKENS` (reader, analyst, admin; optional dataset scopes) or
  `CROSSCHECK_API_TOKEN` with optional `CROSSCHECK_READ_TOKEN`. The latter alone
  does not enable auth. Readers can GET and verify; analysts can also start and
  resume runs. Test the console and SSE with the chosen authenticated proxy.
  Redact authorization headers and query strings. Keep anonymous changes off;
  the default mutation guard covers datasets, contracts and reconciliation,
  not every operator route (`api/middleware.py:253–285`, `api/app.py:626–665`,
  `test_token_scopes.py:49–74`).
- [ ] **Separate trust domains.** Run one configured workspace per API process.
  `CROSSCHECK_WORKSPACE` or CLI `--workspace` scopes the SQLite path and
  `<CROSSCHECK_DATA_DIR>/workspaces/<name>/` for uploads, snapshots, cache,
  contracts, runtime totals and oracle selection. Empty means the flat default.
  Give unrelated operators separate processes, OS identities, volumes, keys
  and database roles. `_CUSTOM` and `PACKS` are process-global (`metrics.py:110–146`).
  Token roles and scopes are not enterprise RBAC or multi-tenant isolation.
- [ ] **Bound resources.** Set proxy request-size, timeout and concurrency limits
  for uploads and verification; the batch schema sets a minimum count
  (`api/schemas.py:134`). Set `CROSSCHECK_TRUST_PROXY=1` only if the trusted
  proxy overwrites forwarded client IPs (`api/middleware.py:182–188`). Limit
  memory, CPU, temporary space and egress. Monitor snapshot growth and test
  restores before pruning (`snapshots.py:22–75`).
- [ ] **Record the acceptance policy.** Pin `CROSSCHECK_APPROVED_DEFINITIONS`
  for verification, review tolerance and record the source of control totals.
  For independent-source requirements configure `CROSSCHECK_ORACLE_DATASET`
  or `CROSSCHECK_ORACLE_PG_DSN` and `CROSSCHECK_REQUIRE_ORACLE=1`. Review runtime
  overrides. Retain the original snapshot, oracle, contract, trusted verification
  key and run log under access controls separate from the serving process.

## Incident response and rotation

1. **Contain and preserve.** Pause publication and affected access. Preserve
   original receipts, run IDs, database and snapshots, configuration versions,
   control approvals and relevant logs in restricted storage. Record the exposure
   window and recipients of bundles or model requests. Do not re-seal evidence.
2. **Rotate affected credentials.** Replace exposed bearer tokens, gateway keys
   or database credentials at their source, reload affected services and close
   existing streams. Confirm old access is denied. For issuer compromise, stop
   signing, replace the key and distribute the new trust anchor separately.
   Retain historical public keys with validity records; quarantine receipts from
   the suspect interval. A valid old signature alone cannot resolve compromise.
3. **Re-establish evidence.** Verify against preserved data and logs in a clean
   environment. Compare definitions and totals with the independent owner,
   rerun affected work and issue clearly identified replacements. Notify affected
   recipients and follow the [private reporting process](../SECURITY.md#reporting).
