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


## Real live model (OpenRouter free tier)

Crosscheck also speaks to any OpenAI-compatible endpoint with a real key. The key is
read from the environment and never logged or committed:

```sh
export CROSSCHECK_MODEL_BASE_URL=https://openrouter.ai/api/v1
export CROSSCHECK_MODEL_API_KEY=sk-or-...   # or OPENROUTER_API_KEY
export CROSSCHECK_MODEL=google/gemma-4-31b-it:free
python scripts/live_model_demo.py
```

or for the serving process (the console then reports the model name and online mode):

```sh
CROSSCHECK_METRIC_CONTRACTS=config/metrics.example.json \
CROSSCHECK_RECONCILIATION=config/reconciliation.example.json \
CROSSCHECK_MODEL_BASE_URL=https://openrouter.ai/api/v1 \
CROSSCHECK_MODEL_API_KEY=sk-or-... \
CROSSCHECK_MODEL=google/gemma-4-31b-it:free \
  .venv/bin/crosscheck serve --port 8000
```

Use only a free model on a zero-credit key. OpenRouter's free-model quota is rate
limited per day; the gateway retries transient 429s, then fails closed (no answer) unless
`CROSSCHECK_MODEL_FALLBACK=policy` is set explicitly. The script prints the actual
`model_mode` (`online` when the model produced the run; `online-fallback` only if you opt
into fallback) and verifies the resulting receipt.
