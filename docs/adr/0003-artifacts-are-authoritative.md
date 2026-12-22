# 0003 - Artifacts are authoritative, never model text

- **Status:** accepted
- **Date:** 2026-12-22

## Context

Agents are fluent. If a model says "the total is $115,722.63" the text is easy to render and
easy to believe. But the model's stated number can drift from the number its own query
produced - a silent, dangerous mismatch. The same applies to a verifier: if it can type the
number it "verified", the verification is theatre.

## Decision

Every number shown or used in a decision comes from a tool artifact:

- The analyst's SQL is executed; the artifact's scalar value is the claim value. If the
  model's stated value differs by more than a cent, the protocol emits `claim.corrected`
  and uses the artifact value.
- The verifier's recompute runs in the tool layer; the challenge value is overwritten with
  the artifact value even when a model wrote the surrounding explanation.
- Artifacts are content-addressed (`sha256` of canonical JSON), so identical work is
  identical bytes and any change is a different id.
- Acceptance compares artifact values, and the receipt stores artifact hashes.

## Consequences

- A model can be wrong without the system being wrong.
- The same principle makes the receipt re-runnable.
- Agents cannot "decide" a number; they decide *what to compute* and *how to explain it*.
