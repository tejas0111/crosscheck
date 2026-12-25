# Online HTTP demo: scripted model simulation

**This is not a real LLM.** `model_mode: online` means Crosscheck used its
OpenAI-compatible HTTP gateway. The replies are scripted for one question on
the bundled dataset. No provider account or API key is needed.

From the repository root in an environment with Crosscheck installed
(`python -m pip install -e .`):

```sh
python scripts/online_demo.py
python scripts/online_demo.py --json
```

The script starts a temporary server on `127.0.0.1` with an OS-assigned port.
The Planner, Analyst, Verifier and Adjudicator use `POST /v1/chat/completions`.
The server shuts down before receipt verification. In JSON mode the banner goes
to stderr and stdout contains one object with `scripted_simulation: true`.

## What to look for

For “What was net revenue in Q3 for enterprise customers?”:

1. `model.called` records the HTTP calls. The Analyst initially states $999.00.
   `claim.corrected` replaces that claim with the executed SQL result, $115,722.63.
2. The join counts some items and refunds multiple times. The independent Python
   calculation finds $97,653.58. After the Adjudicator's critique, the Analyst
   aggregates each table per order before joining and gets **$97,653.58**.
3. The Verifier also supplies a separate SQL query using correlated sums.
   `model.derivation-reexecuted` checks the sealed query against independent
   recomputation on challenge copies. Look for `Receipt verification: PASS`
   or `verified: true` in JSON.

The demo exercises HTTP transport, schema validation, SQL execution, correction
and receipt replay. It does not measure a model's reasoning ability.
