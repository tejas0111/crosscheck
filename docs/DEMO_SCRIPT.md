# Demo script

The rendered source of truth is `scripts/make_video.py` (beats and narration). This
records the shipped cuts. Every number in the hero cut comes from real live-model runs of
the seed data; no customer or metric is claimed. See `docs/demo/NOTES.md` for provenance.

## Hero cut - 80.0 s (`docs/demo/crosscheck-demo.mp4`)

Captured live from the running service using the free model
`cheaperinference/beam-contributor` (`model_mode: online`). Burned-in badge:
`LIVE FREE MODEL - BEAM-CONTRIBUTOR - MODEL_MODE ONLINE`.

| Beat | Length | Visual | Voiceover |
| --- | --- | --- | --- |
| Live hook | 11.1 s | card: $97,653.58, "Verified before it shipped." | "This number is going into a board deck. A live, free AI model ran the query, and Crosscheck verified the answer before it shipped - with a receipt anyone can re-run." |
| Live model run | 17.8 s | console `run_31960e12fefa`: model tag, plan, claim corrected, SQL, verifier, accepted, receipt | "The question: Q3 enterprise net revenue. The free model, beam-contributor, plans the work and writes the SQL. Its stated value is corrected to the artifact: ninety-seven thousand, six hundred fifty-three dollars and fifty-eight cents. Every model call is on the record." |
| Verifier recompute | 13.5 s | console: challenge + accepted verdict | "Then the verifier re-derives it from raw rows. No joins: one hundred thirty-one item rows, twenty refunds, grouped per order. Exactly the same number. Accepted on the first attempt - delta zero." |
| Receipt | 10.3 s | console: receipt with `model_mode online`, verified stamp | "The receipt records model mode online, both artifact hashes, and a verified answer. Verification re-executes both methods and checks every hash." |
| The ledger | 13.4 s | console ledger run: both agree $93,097.63, then ESCALATED (labelled synthetic control) | "Then the harder case. Both methods agree on ninety-three thousand and ninety-seven dollars for Q3 completed midmarket revenue. A labelled synthetic control total disagrees, so Crosscheck blocks publication anyway." |
| The tamper lab | 9.1 s | `/verify?run=run_31960e12fefa`: edited +$1, re-sealed, REJECTED (2 of 17 checks failed: signature + answer) | "Or try to forge the receipt: edit the answer, recompute the seal, and re-seal it. Re-execution catches the forgery and names the failing check." |
| Close | 4.9 s | card: Crosscheck / "Don't trust the agents. Trust the protocol." | "Crosscheck. Don't trust the agents. Trust the protocol." |

## Short cut - 66.7 s (`docs/demo/crosscheck-demo-60s.mp4`)

The live-model hero cut without the 13.4 s ledger beat (live run, verifier recompute,
receipt, tamper lab and close remain), with its own captions
(`docs/demo/crosscheck-demo-60s.srt`).

## Technical walkthrough - 126.9 s (`docs/demo/crosscheck-walkthrough.mp4`)

Fourteen beats: what it is, the protocol, the claim, the challenge, the dispute, the
ruling, the retry, the receipt, receipt re-execution, the evaluation, sources, MCP, the
engineering, close. Recorded earlier under the deterministic **offline policy** and still
burns the `OFFLINE POLICY - NO MODEL KEY` badge; captions and transcript are next to it.

## Earlier plan

The first draft of this document was written before the code and described a different
cut with different numbers. Earlier shipped cuts (81.9 s hero / 61.9 s short) told the
offline-policy fan-out dispute story; their history is in `docs/PROGRESS.md`.
