## What this changes

<!-- One paragraph. Link the issue if there is one. -->

## Evidence

- [ ] Tests added or updated (`make check` passes)
- [ ] Protocol invariants unchanged (or changed with an ADR)
- [ ] No secret in code, logs, events or fixtures
- [ ] Numbers shown to users come from artifacts, not model text
- [ ] Docs updated if behaviour changed
- [ ] `make check` passes (ruff, mypy, pytest)

## Checklist

- [ ] Conventional commit format: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`
- [ ] One logical change per commit
- [ ] Behaviour changes have corresponding tests
- [ ] Protocol transitions in `tests/test_protocol.py` are not weakened
- [ ] Event log is append-only (no edit/delete of past events)
- [ ] User-facing numbers come from artifacts, not model text
- [ ] No secrets in logs, events, or fixtures (use `.env`, gitignored)
- [ ] Docs updated if behaviour changed

## Notes for the reviewer

<!-- Anything subtle, a tradeoff, or something you want a second opinion on. -->