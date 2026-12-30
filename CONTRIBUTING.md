# Contributing

Thanks for taking a look. This project values small, reviewable changes with evidence
behind them.

## Setup

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev,signing]"
.venv/bin/python -m pytest
```

## Before you open a PR

```bash
make check        # ruff + mypy + pytest
```

- Every behaviour change needs a test. The protocol transitions in
  `tests/test_protocol.py` are the contract - do not weaken them to make code pass.
- Keep the event log append-only. If you need new state, add an event type and project it;
  never edit or delete past events.
- Numbers shown to users must come from artifacts, never from model text.
- No secret ever goes in a log, an event or a fixture. Use `.env` (gitignored).

## Commit style

Conventional commits: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
One logical change per commit.

## Architecture decisions

Non-trivial design changes need an ADR in `docs/adr/`. Copy the shape of an existing one:
context, decision, consequences, alternatives.

## Code style

- Python 3.11+, full type hints, `ruff` line length 100.
- Frontend: no framework, no build step. Semantic HTML, `textContent` for data, no
  `innerHTML` with untrusted values.
- Accessibility is a requirement, not a nice-to-have: keyboard paths, labels, and
  reduced-motion behaviour for anything that moves.

## Reporting bugs

Use the issue template and include the run id if you have one. A run is reproducible if
you include the question and the dataset hash (both are shown in the docket).

## DCO & Apache-2.0 Contribution

By contributing, you agree that your contributions are licensed under the project's
Apache-2.0 license (see LICENSE). This project follows the [Apache Contributor
Guidelines](https://www.apache.org/foundation/contributing.html). No separate DCO file
is required; by opening a pull request, you agree to the license terms.
