# What the demo videos show - and what they do not

All three videos were recorded in an environment with **no model API key**. They show
Crosscheck running its documented **offline policy**: deterministic agent code, labelled
as such everywhere — an on-screen `OFFLINE POLICY - NO MODEL KEY` badge is burned into
every frame (`scripts/badge_videos.py`), and `/api/health` reports
`"model":"offline-policy"`.

- **What is real in them:** the protocol, the SQL sandbox, the dispute, the adjudicator's
  ruling, the retry, the accepted answer and the receipt are all executed - nothing is
  typed into the frames by hand.
- **What is not shown:** a hosted LLM generating the queries or the ruling. That path is
  implemented (any OpenAI-compatible endpoint) and covered by
  `tests/test_llm_path.py` against a scripted gateway, but it has not been recorded
  against a real model.
- **Tamper check:** the 81.9 s hero cut now includes the `/verify` tamper lab: a real
  sealed receipt is edited (`+$1`) and re-sealed, and re-execution rejects it while naming
  the failing `answer` check (the seal passes). The ledger beat shows both methods agreeing
  on Q3 midmarket revenue while the labelled synthetic control total in
  `config/reconciliation.example.json` blocks publication. Automated tamper coverage lives
  in `tests/test_e2e.py`
  (`test_the_receipt_seal_catches_a_change_no_re_execution_would`),
  `tests/test_verifier.py`, `tests/test_chain_enforcement.py`, and `bash scripts/verify.sh`.
- **Why:** no model key is available in this environment. If you supply one
  (`CROSSCHECK_MODEL_BASE_URL`, `CROSSCHECK_MODEL_API_KEY`, `CROSSCHECK_MODEL`), the
  demo can be re-recorded with the model path.
