# What the demo videos show - and what they do not

**Walkthrough clarification (1:10–1:24).** Portable `verify` reruns rejected and
accepted calculations, checks ruling counts and nonempty critiques, and verifies the
hosted signature. It does not judge the reasoning or replay the event chain. The ZIP
contains an event digest, not the log. Add `--db path/to/run.db` with the original
run database to check the chain, event digest, stored receipt hash, model mode and
tolerance against the log.

## Hero cut (80.0 s) and short cut (66.7 s): recorded on a live free model

`docs/demo/crosscheck-demo.mp4` and `docs/demo/crosscheck-demo-60s.mp4` were captured on
2026-12-26 from the running service backed by a **real online model call**. The service
ran with a free model through an OpenAI-compatible gateway:

- endpoint: FreeAI-compatible base URL (operator-supplied via environment; key never
  committed or logged)
- model: `cheaperinference/beam-contributor`
- `/api/health`: `"model":"online","model_name":"cheaperinference/beam-contributor"`
- the frames are real screenshots of that service and carry a burned-in badge:
  `LIVE FREE MODEL - BEAM-CONTRIBUTOR - MODEL_MODE ONLINE`
  (`scripts/badge_videos.py`)

Two real live runs appear in the film:

| Run | What happened | Evidence |
| --- | --- | --- |
| `run_31960e12fefa` | Q3 enterprise net revenue. Four live model calls (planner, analyst, verifier twice). The analyst's stated value was corrected to its SQL artifact: **$97,653.58**. The verifier re-derived the same value from 131 item rows / 20 refunds. `ACCEPTED` on attempt 1, delta $0.00. Receipt verified with `model_mode: online`. | `assets/video/shots/live-console.png`, `live-receipt.png` |
| `run_df2f458bffea` | Q3 completed-midmarket net revenue. Live model run: both methods agree on **$93,097.63**, then the run **escalates** because the labelled reconciliation control total ($91,500.00) disagrees (the shipped fixture is synthetic, not a real GL). No receipt. | `assets/video/shots/ledger-live.png` |

The tamper beat is the live `/verify` lab loaded with that same live receipt
(`/verify?run=run_31960e12fefa`): the answer is edited by `+$1` (to $97,654.58) and
re-sealed, then verification reports **REJECTED - Forgery caught: 2 of 17 checks failed**
on `signature` and `answer` (the seal check passes). Hosted receipts are Ed25519-signed
(public key `config/receipt-public-key.pem`); editing and re-sealing breaks the signature. See `assets/video/shots/verify-tamper.png`.

The opening card shows only the live run's output ($97,653.58, run id, model name,
`model_mode online`), not the earlier offline-policy demo figures. The narration for the
new beats was generated with neural TTS (`edge-tts`, `en-US-AndrewNeural`).

### What is still not claimed

- The seed warehouse (`data/demo`) is synthetic test data, not real customer data.
- The ledger control total in `config/reconciliation.example.json` is a labelled synthetic
  fixture. The escalation logic is real; the external ledger is not a live GL feed.
- The free model can be rate-limited or unavailable. The recording is evidence of one
  real online session; `bash scripts/verify.sh` and `tests/test_online_http.py` prove the
  code paths without needing that provider. `pages` replay uses the committed real run
  JSON (`web/assets/demo-run.json`) and needs no backend.
- The model's planner/analyst/verifier prompts are supported by deterministic checks
  (metric contracts, schema validation, artifact binding), so the model proposes while the
  protocol verifies.

## Technical walkthrough (126.9 s): offline policy, labelled

`docs/demo/crosscheck-walkthrough.mp4` (2:07 technical walkthrough) was recorded
earlier in an environment with **no model API key**, under the documented deterministic
**offline policy**. It keeps its burned-in `OFFLINE POLICY - NO MODEL KEY` badge in every
frame, and its narration describes the protocol, not a hosted model. It is still accurate
for the protocol mechanics (state machine, SQL vs row-level recompute, adjudication,
budget, refusal paths).

## Reproduce the renders

```sh
python scripts/capture.py ...                    # or capture live /console?run=<id>&still=1
python scripts/make_cards.py livehook
python scripts/make_video.py                     # -> assets/video/crosscheck-demo-90s.mp4
python scripts/make_video.py --exclude ledger --reuse --out crosscheck-demo-60s.mp4
python scripts/badge_videos.py                   # badges raw renders into docs/demo/
python scripts/make_subtitles.py demo demo-60s   # SRT/VTT + soft subs; also web/assets/demo.vtt
cp docs/demo/crosscheck-demo.mp4 web/assets/demo.mp4
```

The walkthrough is unchanged from the offline-policy build; do not re-badge it with the
live-model badge.
