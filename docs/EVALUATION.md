# Evaluation

Shadow-mode evaluation of the protocol (`scripts/evaluate.py`): run it on datasets
whose answer is known by construction and classify every result. The number that
matters is the **false-accept count** - an accepted wrong answer is the failure the
product exists to prevent.

20 seeds x (revenue, order count, AOV, MRR) = 80 runs:

| metric | accepted-correct | accepted-wrong | escalated | failed |
| --- | ---: | ---: | ---: | ---: |
| revenue | 20 | 0 | 0 | 0 |
| order_count | 20 | 0 | 0 | 0 |
| aov | 20 | 0 | 0 | 0 |
| mrr | 20 | 0 | 0 | 0 |

**80 accepted, 0 wrong (false-accept rate 0.0%), 0 escalated, 0 failed; 80 needed a
dispute and retry.**

## What this shows

On data the two methods were not written around, the first (naive) method was wrong in
all 80 runs, the protocol caught every one, adjudicated, and accepted the retry only
after the independent method agreed - and every accepted number equalled the plan's
truth (a value neither method produced).

## What it does not show

- The truth comes from the same plan that built the data. A shared wrong *definition*
  between the two methods is not measured here; see the README's "What this cannot
  catch".
- These are small synthetic datasets running the offline policy. No model-backed run
  is included.
- 80 runs is a sample, not a proof: the claim is "no false accepts observed", not
  "none is possible".

Regenerate with `.venv/bin/python scripts/evaluate.py --seeds 20`; it exits non-zero if
anything is falsely accepted.
