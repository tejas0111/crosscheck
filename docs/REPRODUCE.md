# Reproducing Crosscheck

Every number in the README, the demo and the submission comes from the shipped seed
data. This page is how to get the same results yourself.

## 1. Environment

```bash
git clone <repo> crosscheck && cd crosscheck
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev,signing]"
```

Dependencies are pinned by `uv.lock` (generated with `uv lock`). Python 3.11 or 3.12.
The `signing` extra supplies Ed25519 verification for the signed sample receipts (the
full CI matrix also installs `duckdb` and `postgres` extras). No API key, GPU, database
or network access is needed after installation.

## 2. One command that proves it

```bash
bash scripts/verify.sh
```

It runs, in order: `ruff`, `mypy`, the 1,209-test suite, a real protocol run whose receipt
is re-verified, the independent-oracle demo fixture, and an MCP server smoke test.
Success looks like:

```
Crosscheck verification (/path/to/crosscheck)

  PASS  lint (ruff)
  PASS  types (mypy)
  PASS  tests (pytest)
  PASS  protocol run
  PASS  independent oracle (demo fixture)
  PASS  MCP server

ALL CHECKS PASSED (6)
```

The same script is the CI test step, so "it works on my machine" and "CI is green" mean
the same thing. If the host's `/tmp` is small or full, point pytest's temp directory at a
larger filesystem: `TMPDIR=$PWD/.tmp bash scripts/verify.sh` (the script itself needs no
network access or model key).

## 3. Reproduce the demo numbers by hand

```bash
crosscheck run "What was net revenue in Q3 for enterprise customers?"
# verified answer: $97,653.58, 2 attempts
crosscheck run "How many orders were there in Q3 for enterprise customers?"
# verified answer: 55 orders
crosscheck run "What was the average order value in Q3 for enterprise customers?"
# verified answer: $1,775.52
crosscheck verify-all --db crosscheck.db  # Audit the latest 1000 runs; no stored receipts exits 0.
```

The dataset is generated with a fixed seed (`demo_dataset(seed=54)` in
`src/crosscheck/dataset.py`) and written to `data/demo/*.csv`. Regenerating it produces
byte-identical tables, so the disputes are identical too.

With `duckdb` installed, `run` and `verify` accept `--dataset` pointing to a `.parquet`
or `.pq` file or a directory of them. File stems become table names; CSV files take
precedence in mixed directories.

## 4. Reproduce the video

The rendered frames and cards are committed under `assets/video/`. With `ffmpeg` and
`edge-tts` installed:

```bash
python scripts/make_cards.py     # typographic cards (needs Chromium)
python scripts/make_video.py     # main cut; --exclude ledger --out ... for the short cut
```

`scripts/make_cards.py` and the screenshot capture need a working Chromium. On a normal
machine that is `playwright install chromium` or a system Chrome; in the review sandbox
Chromium is unstable, which is why the frames are committed.

## 5. Reproduce the benchmark

```bash
python scripts/bench.py         # writes docs/BENCHMARK.md
```

Numbers are machine-dependent; the committed `docs/BENCHMARK.md` records the 4-vCPU
sandbox run (median about 10 ms per disputed run; 8 concurrent runs vary with load - the committed `docs/BENCHMARK.md` has the current figures).

## 6. What cannot be reproduced in the review sandbox

| Thing | Why | What to do |
| --- | --- | --- |
| `docker compose up --build` | no Docker daemon in the sandbox | run it on any machine with Docker; CI builds and smoke-tests the image |
| Fresh browser screenshots | Chromium is killed after a few seconds | use the committed frames, or run the app in a browser yourself |
| A hosted-model run | no model API key | set `CROSSCHECK_MODEL_BASE_URL` and `CROSSCHECK_MODEL_API_KEY` |

## 7. Determinism notes

- Protocol runs are deterministic with the offline policy: same question, data and
  settings produce the same artifacts (content-addressed) and the same answer.
- The event log contains timestamps, so event hashes differ between runs; artifact
  hashes and receipt step hashes do not.
- `pytest` uses no network and no sleeps beyond the API polling helper.
