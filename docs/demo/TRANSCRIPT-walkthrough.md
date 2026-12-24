# Transcript - crosscheck-walkthrough.mp4

Narration with cue timings. The captions are embedded in the MP4 as a soft subtitle
track and exported as `.srt` / `.vtt` next to it.

| Time | Narration |
| --- | --- |
| 00:00 | This is Crosscheck, a multi-agent protocol for answers that can be |
| 00:04 | checked. |
| 00:04 | A model can be wrong; the protocol is what is right. |
| 00:08 | A run is a protocol, not a chat. |
| 00:10 | The planner decomposes the question. |
| 00:13 | The analyst proposes a number with executable SQL. |
| 00:16 | The verifier must re-derive it by a different method. |
| 00:19 | The adjudicator rules when they disagree. |
| 00:22 | The analyst writes one read-only query, runs it in a sandbox, |
| 00:26 | and claims the result. |
| 00:27 | The claim is bound to the artifact: if the stated number |
| 00:31 | does not match what the query returned, the protocol corrects it. |
| 00:35 | The verifier is forbidden from repeating that method. |
| 00:38 | It walks the raw rows in Python, groups them per order, |
| 00:42 | and reports what a naive join would have produced. |
| 00:45 | Here the two methods disagree by eighteen thousand dollars. |
| 00:49 | The verdict is disputed. |
| 00:51 | Nothing is published as an answer. |
| 00:53 | The adjudicator compares each number with the evidence, names the join |
| 00:57 | as the culprit, and writes a targeted critique: pre-aggregate per order. |
| 01:02 | The analyst retries with that critique, and the verifier agrees exactly. |
| 01:07 | Accepted. |
| 01:08 | The answer is sealed in a receipt. |
| 01:10 | Anyone can re-run it: verify re-executes both methods, including the rejected |
| 01:16 | attempt and the ruling. |
| 01:17 | Tamper with one value in the receipt and verification fails: the |
| 01:21 | seal, the event chain and both methods are checked again. |
| 01:25 | On four hundred plan-built runs the first method was wrong every |
| 01:29 | time, the protocol caught every dispute, and no wrong answer was |
| 01:33 | accepted. |
| 01:34 | Point it at CSV, an existing SQLite database or DuckDB. |
| 01:38 | Declare a metric once and both methods pick it up. |
| 01:42 | It is also a tool for other agents: an MCP server |
| 01:46 | exposing ask data, verify receipt and list datasets. |
| 01:50 | And the engineering is checkable: a test suite for every protocol |
| 01:54 | invariant, a CI matrix, Docker, per-run budgets and crash-resume. |
| 01:59 | One command runs exactly what CI runs. |
| 02:02 | Crosscheck. |
| 02:03 | Don't trust the agents. |
| 02:05 | Trust the protocol. |
