# 0006 - Receipts prove the correction, not only the answer

- **Status:** accepted
- **Date:** 2026-12-22

## Context

A receipt that records only the accepted methods shows the answer was reproducible
*after* the fix. It does not show that there was a fix - or that the system caught a real
error rather than asserting one in the UI. For an audit artifact that is the interesting
part: the wrong number, the evidence against it, and the ruling.

## Decision

A receipt carries three layers:

1. `rejected_steps` - the artifacts of the attempt that failed verification (the SQL that
   produced the naive number, and the independent value that contradicted it);
2. `rulings` - the adjudicator's structured ruling (culprit, critique, actionable);
3. `steps` - the accepted attempt.

`crosscheck verify` re-executes **all** of them against the dataset. A tampered rejected
step fails the same way a tampered accepted step does.

## Consequences

- The receipt is evidence of the correction: re-running it reproduces the error and the
  fix, not just the final number.
- The receipt is larger, and verification does more work (two extra queries) - acceptable
  for an audit artifact.
- Receipts are only as complete as the orchestrator's record of the attempt; a resumed run
  that cannot reconstruct an artifact hash omits that rejected step rather than inventing
  one.

## Alternatives considered

- **A separate "audit log" file** - rejected: two artifacts that can drift; one sealed
  object is simpler to hand to a third party.
- **Store the whole event log in the receipt** - rejected: it duplicates the run store and
  makes the receipt heavy without adding a checkable claim.
