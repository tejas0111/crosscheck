# Evaluation

Shadow-mode evaluation of the protocol (`scripts/evaluate.py`): run it on datasets
whose answer is known by construction and classify every result. The number that
matters is the **false-accept count** - an accepted wrong answer is the failure the
product exists to prevent.

100 seeds x (revenue, order count, AOV, MRR) = 400 runs:

| metric | accepted-correct | accepted-wrong | escalated | failed |
| --- | ---: | ---: | ---: | ---: |
| revenue | 100 | 0 | 0 | 0 |
| order_count | 100 | 0 | 0 | 0 |
| aov | 100 | 0 | 0 | 0 |
| mrr | 100 | 0 | 0 | 0 |

**400 accepted, 0 wrong (false-accept rate 0.0%), 0 escalated, 0 failed; 400 needed a
dispute and retry; 0 of 400 accepted answers disagreed with DuckDB.**

With zero failures in 400 accepted runs, the 95% upper bound on the false-accept rate
is about 3/400 = **0.75%** (the rule of three). It is a bound, not a point estimate of
perfection.

## Adversarial openings

The protocol is also run with the analyst's first query replaced by three
deliberately wrong queries that are *not* the policy's own seeded mistake - gross
revenue without refunds, all-time revenue, and the wrong segment - five seeds each.
**15 runs, 0 accepted wrong.** So the result does not depend on the demo's
choreography.

## Cross-engine agreement

Every accepted answer is re-computed by a second SQL engine (DuckDB, a dev
dependency) over the same tables: 0 of 400 disagreed. That does not make the methods
independent of their author, but it does rule out an engine-specific quirk in the
accepted numbers.

## What this shows

On data the two methods were not written around, the first (naive) method was wrong in
all 400 runs, the protocol caught every one, adjudicated, and accepted the retry only
after the independent method agreed - and every accepted number equalled the plan's
truth (a value neither method produced).

## What it does not show

- The truth comes from the same plan that built the data. A shared wrong *definition*
  between the two methods is not measured here; see the README's "What this cannot
  catch".
- These are small synthetic datasets running the offline policy. No model-backed run
  is included.
- 400 runs is a sample, not a proof: the claim is "no false accepts observed" with a
  0.75% upper bound, not "none is possible".

Regenerate with `.venv/bin/python scripts/evaluate.py --seeds 100`; it exits non-zero if
anything is falsely accepted.
