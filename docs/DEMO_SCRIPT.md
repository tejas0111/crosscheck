# Demo script

Decided before the code. Every feature in the build must serve one of these moments.

## Hero cut - 90 seconds

| Time | Beat | Visual | Voiceover |
| --- | --- | --- | --- |
| 0:00-0:05 | **Hook** | The number `$482,910` in red, stamped DISPUTED, then it flips to `$441,375` green, stamped VERIFIED. | "This agent almost shipped a wrong number. It caught itself." |
| 0:05-0:20 | **Problem** | A chat window confidently answering `$482,910`; a cursor copies it into Slack. Cut to a second window showing the correct total from a spreadsheet. | "AI assistants give you a number with total confidence and no evidence. In data work, that number goes into a board deck, and nobody finds out it was wrong until it matters." |
| 0:20-0:50 | **Solution** | The Crosscheck screen. Type the question. Watch: Analyst card (SQL + result), Verifier card (a different method), verdict DISPUTED, Adjudicator ruling highlighted, retry, VERIFIED. | "Crosscheck makes agents prove it. The analyst proposes a number with the query that produced it. A verifier re-derives the same number a different way - not the same query twice. When they disagree, an adjudicator looks at both artifacts and names the culprit before anything is shown to you." |
| 0:50-1:10 | **Wow** | Slow the dispute: the two numbers side by side, the fan-out row counts (`1,842 rows in, 2,109 rows after the join`), the ruling text, then the retry query and the green stamp. | "Watch it happen. The join duplicated item rows for every refund, so revenue was counted twice. The system noticed, explained why, and fixed it - and you can see every step." |
| 1:10-1:20 | **Proof** | Click the receipt, show the hash chain, run `crosscheck verify receipt.json` -> PASS in a terminal. | "The answer comes with a receipt. Anyone can re-run it and check the math themselves." |
| 1:20-1:30 | **Close** | Logo, one line, repo URL. | "Crosscheck. Don't trust the agents. Trust the protocol." |

Rules: conversational voiceover, short sentences, no buzzwords, no claimed customers or
metrics. Every number shown is produced by a real run of the seed dataset.

## Technical walkthrough - produced: 1:41 (`docs/demo/crosscheck-walkthrough.mp4`)

The outline below was the plan; the produced cut is tighter (the narration is ~4 words/s):

1. 0:00-0:25 - Problem + one-sentence product.
2. 0:25-0:55 - Architecture diagram: protocol engine, event log, agent roles, tool sandbox.
3. 0:55-1:35 - A full run, narrated: plan, propose, execute, challenge, dispute, adjudicate, retry, accept.
4. 1:35-2:05 - The receipt and `crosscheck verify`; what happens when the data changes (FAIL).
5. 2:05-2:35 - What the architecture gives you: crash resume, replay/fork, budget guard, typed outputs, injection handling.
6. 2:35-2:55 - Honest model story: OpenAI-compatible gateway; the demo policy is deterministic so every number is reproducible.
7. 2:55-3:00 - Close.

## Social cut - 60 seconds

Hook (0-5), problem (5-15), the disputed flip (15-40), receipt (40-50), close (50-60).
Same assets, tighter edit.
