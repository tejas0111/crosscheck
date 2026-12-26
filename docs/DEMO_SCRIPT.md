# Demo script

The rendered source of truth is `scripts/make_video.py` (beats and narration). This
records the shipped cuts. Every number in them comes from a real run of the seed data;
no customer or metric is claimed.

## Hero cut - 82.7 s (`docs/demo/crosscheck-demo.mp4`)

| Beat | Visual | Voiceover |
| --- | --- | --- |
| Hook | card | "This number is going into a board deck. It is wrong by eighteen thousand and sixty-nine dollars. Crosscheck caught it." |
| The number | console: claim + SQL | "An analyst asks for Q3 enterprise revenue. The query joins orders, items and refunds and reports one hundred fifteen thousand, seven hundred twenty-two dollars." |
| The catch | console: challenge | "A verifier re-derives the same number a different way: raw rows, grouped per order, no joins. It gets ninety-seven thousand, six hundred fifty-three. Not close." |
| The ruling | console: adjudication | "The adjudicator reads both artifacts and explains the gap: every refund duplicated every item row. It names the culprit and asks for a targeted fix." |
| The fix | console: accepted | "The analyst retries with a pre-aggregated query. Both methods now agree - and only now is the number shown." |
| The receipt | console: receipt | "The answer ships with a receipt: both methods, both hashes, the rejected attempt and the ruling." |
| The ledger | console: escalated | "Then the harder case. Both methods agree on one hundred seven thousand, six hundred fifty-five dollars for Q3 midmarket revenue. A certified ledger total disagrees, so Crosscheck blocks publication anyway." |
| The tamper lab | `/verify`: rejected | "Or try to forge the receipt: edit the answer, recompute the seal, and re-seal it. Re-execution catches the forgery and names the failing check." |
| Close | card | "Crosscheck. Don't trust the agents. Trust the protocol." |

## Short cut - 61.9 s (`docs/demo/crosscheck-demo-60s.mp4`)

The hero cut without the ledger and receipt beats (the fan-out dispute, tamper lab and
close remain), with its own captions (`docs/demo/crosscheck-demo-60s.srt`).

## Technical walkthrough - 126.9 s (`docs/demo/crosscheck-walkthrough.mp4`)

Fourteen beats: what it is, the protocol, the claim, the challenge, the dispute, the
ruling, the retry, the receipt, receipt re-execution, the evaluation, sources, MCP, the
engineering, close. Captions and transcript next to it.

## Earlier plan

The first draft of this document was written before the code and described a different
90 s cut with different numbers. The shipped cuts above supersede it; the history is in
`docs/PROGRESS.md`.
