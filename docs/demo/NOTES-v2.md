# Crosscheck launch v2 — The missing $19,201

[Film (78.25 s)](crosscheck-launch-v2.mp4) · [Timed script (VTT)](crosscheck-launch-v2.vtt) · [SRT](crosscheck-launch-v2.srt)

The service serves [the MP4](../../web/assets/launch-v2.mp4) at `/assets/launch-v2.mp4` and [its captions](../../web/assets/launch-v2.vtt) at `/assets/launch-v2.vtt`. The Pages build uses the `/crosscheck` prefix: [film](https://tejas0111.github.io/crosscheck/assets/launch-v2.mp4) · [captions](https://tejas0111.github.io/crosscheck/assets/launch-v2.vtt). The web copies must match the files here byte for byte.

The film follows one recorded online run, `run_9be9faf8b3f3-p2`, from a faulty SQL join through a signed receipt and a $1 edit. At 01:00.25 it switches to a separate, deterministic offline example. All orders are synthetic. The film compresses events for explanation; its timing does not measure service latency.

## Script and evidence

Sources: run evidence at `e782d30`, the temporary review service on 2026-12-30 and the [release suite count at `cd91563`](https://github.com/tejas0111/crosscheck/blob/cd91563/README.md#testing-and-quality). The sidecars contain the full narration, with spoken amounts written as figures.

| Time | Story | Evidence |
| --- | --- | --- |
| 00:00–00:09 | One bad join. Would you publish $8,782.67 for March enterprise revenue? | [March report](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report), **Rejected attempt**. This was the query result, not the model’s initial stated value. |
| 00:09–00:21.50 | The verifier groups raw rows by order in Python without joins. It gets $27,983.67. Publication stops. | [Protocol](../../README.md), [run record](../model-evidence.json), [scenario](../SCENARIOS.md#see-the-correction-in-30-seconds). The March run is part 3 of the monthly trend, excluded from top-level counts. |
| 00:21.50–00:38.50 | Nine orders, two with refunds. The inner join dropped seven. The adjudicator identifies the join; the analyst retries with `LEFT JOIN`. | [Event log](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/events.json) and the report’s ruling. The original plain `JOIN` on aggregated refunds is an inner join. The animation uses the actual nine IDs, item subtotals and refunds from the [seed CSVs](../../data/demo/). |
| 00:38.50–00:47.50 | Both methods now agree to the cent. The hosted Ed25519-signed receipt retains both attempts. | Report, **Accepted methods**, **Rejected attempt** and signature. Receipt SHA-256 begins `05c716c81c3c132d`. |
| 00:47.50–01:00.25 | Replay both attempts. Add $1 and recompute the seal. The seal passes but the signature and answer fail. | Actual Chromium captures of the [March tamper lab](https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/verify?run=run_9be9faf8b3f3-p2): 26/26 before, 24/26 after **Edit the answer (+$1)** with re-sealing enabled. The edited copy reads $27,984.67 against $27,983.67 in evidence. |
| 01:00.25–01:08.50 | Try a different dispute offline. In Q3 a join duplicates items instead of dropping orders. | Ran [scene one](../SCENARIOS.md#1-catch-the-fan-out-methods-disagree---verified-retry) locally with no model endpoint. Rejected SQL $115,722.63, recompute $97,653.58, retry both $97,653.58. |
| 01:08.50–01:18.25 | The two methods share a snapshot and definition. Synthetic data, no customer pilot, temporary sandbox. “A second method, or no answer.” | [Limits](../STATE.md), [landing page](../../web/index.html), [1,288 tests collected](../../README.md#testing-and-quality) at `cd91563`. The count describes the suite, not the tests run for this edit. |

### Check the arithmetic

Filter `orders.csv` for enterprise, 2026-03-01 through 2026-03-31 inclusive, all statuses. For each order, sum `qty × unit_price` in `order_items.csv` and subtract `amount` from `refunds.csv`, using zero where no refund exists. Recomputed from the CSVs with decimal arithmetic:

- `O-1257` and `O-1600` alone: $9,278.00 − $495.33 = **$8,782.67**.
- All nine: $28,479.00 − $495.33 = **$27,983.67**. The seven omitted orders account for **$19,201.00**.

The [older evidence export](../model-evidence.json) shows 25 checks for this child. The filmed portable verifier also checks `external_truth.consistent` ([version note](../ONLINE_DEMO.md)). Portable verification re-executes the calculations; it does not replay the event chain or judge the critique. The two methods do not establish independent ledger truth. The separate [AOV dispute](../FAQ.md#which-errors-did-crosscheck-catch) was a Crosscheck extraction error: the model’s SQL had the right AOV.

After [local setup](../../README.md), the Q3 example works even if the sandbox is unavailable:

```sh
unset CROSSCHECK_MODEL_BASE_URL
crosscheck run "What was net revenue in Q3 for enterprise customers?" --dataset data/demo
```

## Production and verification

Editorial graphics were rendered with Pillow and FFmpeg using the site’s paper, dispute and verdict colors and the bundled Fraunces, Inter and IBM Plex Mono fonts ([OFL files](../../web/assets/fonts/files/)). The receipt panels and edit controls are cropped from the running verifier. Narration: `edge-tts`, `en-US-AvaNeural`. Original synthesized mallet, bass and tap sounds were mixed under the speech. Audio was checked by meters, not by human listening.

- `ffprobe`: 78.250 s on both streams, 4,695 frames at 60 fps, 1920×1080 H.264 High, yuv420p BT.709, AAC-LC 48 kHz stereo. Fast-start MP4, 18,316,279 bytes. FFmpeg EBU R128: −16.0 LUFS integrated, −3.6 dB true peak.
- Full decode: `ffmpeg -v error -xerror -i docs/demo/crosscheck-launch-v2.mp4 -map 0:v -map 0:a -f null -` exited 0.
- Inspected a contact sheet of eight decoded 1920×1080 PNGs (3, 19.8, 31, 37.5, 50, 58, 63 and 76 s). The amounts, join labels, verdicts and caption shelf are legible, with no clipping in these samples.
- English captions are burned in. Both sidecars have 26 matching, ordered, non-overlapping cues, at most two lines of 42 characters each, ending at 78.170 s. Tesseract read all 26 burned-in cue midpoints correctly after normalizing apostrophes.
- Existing film and Pages integration checks: `tests/test_deploy_config.py::test_demo_page_embeds_both_films_and_captions_match_the_video` and `tests/test_pages_build.py` both passed. They cover the existing embeds, not this standalone file.
- MP4 SHA-256: `183f40ce8a7cc0a4a889f7d5fc135fd69d5b81b7d64dea590ae186f5c01a0d3c`.
