# 0004 - An honest offline policy, not a fake model

- **Status:** accepted
- **Date:** 2026-12-22

## Context

The build environment has no hosted model key and no local model runtime. A hackathon
judge must be able to run the demo with zero setup, and the demo must be honest: no
fabricated model output, no pre-recorded "AI magic".

## Decision

The model gateway is a boundary with two implementations:

1. `OpenAICompatGateway` - any OpenAI-compatible endpoint, configured by environment.
2. No gateway at all - each agent falls back to a documented deterministic *policy*
   (intent parsing, ordinary-then-corrected SQL, row-level recompute, evidence-based ruling).

The offline path is labelled as a policy everywhere it can be seen: in the README, the
docs, the demo notes, `/api/health` (`"model": "offline-policy"`), the console header
(`model: offline-policy`) and the code docstrings. It is never presented
as a language model.

## Consequences

- The protocol, tools, guardrails and UI are fully exercised and reproducible without a key.
- The model path is real code, not a stub, and is unit-tested with a fake gateway.
- The demo's intelligence is in the orchestration and verification, which is the product's
  thesis anyway.
- A judge with a key can switch to real model reasoning by setting one environment variable.
