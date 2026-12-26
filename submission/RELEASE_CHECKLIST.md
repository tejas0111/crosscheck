# Release handoff (user-only steps)

The assistant never pushes, uploads credentials, or clicks final submit. These are
the exact steps to turn the verified local build into a filed Devpost submission.
Every command below avoids printing secrets.

## 1. Publish the repository

The local git bundle at `/data/workspace/crosscheck.bundle` contains the full
history (current HEAD is in `git log --oneline -1`; the bundle is refreshed after
every verified commit). From the project root:

```bash
export GITHUB_TOKEN=...        # set in your shell, never printed or committed
git bundle create /data/workspace/crosscheck.bundle --all
gh repo create crosscheck --public --source=. --remote=origin --push
```

Or without `gh`:

```bash
git remote add origin https://github.com/<owner>/crosscheck.git
git push -u origin master
```

Then replace `[TO CONFIRM - push first]` in `submission/SUBMISSION.md` (and the
GitHub repo field in the Devpost form) with the public URL.

## 2. Host the demo video

Upload `docs/demo/crosscheck-demo.mp4` (73.5 s main cut) and optionally
`docs/demo/crosscheck-walkthrough.mp4` (126.9 s technical walkthrough) to
YouTube or Vimeo as Public or Unlisted, then paste the main URL into
`submission/SUBMISSION.md` and the Devpost Video URL field. Captions
(`docs/demo/crosscheck-demo.srt`, `.vtt`) and transcripts are included.

## 3. Optional: run a real model-backed evaluation

No real LLM was used in the shipped videos or evaluations (`docs/demo/NOTES.md`).
With an OpenAI-compatible endpoint:

```bash
export CROSSCHECK_MODEL_BASE_URL=https://your-endpoint/v1
export CROSSCHECK_MODEL_API_KEY=...     # never printed or committed
export CROSSCHECK_MODEL=subq-savant-1.4-free
export CROSSCHECK_MODEL_FALLBACK=none   # refuse instead of silently using the offline policy

crosscheck run "What was net revenue in Q3 for enterprise customers?" --json > receipt.json
crosscheck verify receipt.json --dataset data/demo --json
```

`Receipt.model_mode` seals `online`, `online-fallback`, or `offline-policy`, and
`verify_receipt` checks it against the event log, so fallback is never hidden.

## 4. Durable deployment (optional but recommended)

The instabox URL dies when the sandbox stops. `docker compose up --build`
reproduces the API + console durably on any host. Set `CROSSCHECK_API_TOKEN`
on any public deployment (dataset mutations are denied by default without it).
To pin approved business definitions for verifiers:

```bash
export CROSSCHECK_APPROVED_DEFINITIONS=revenue:booked-all-statuses-v1,mrr:latest-subscription-row-v1
```

## 5. Final review and Devpost submit

- Run `bash scripts/verify.sh` and `.venv/bin/python scripts/audit_submission.py`.
- Review `submission/SUBMISSION.md`, `submission/BUSINESS_CASE.md`, and
  `docs/EVALUATION.md` (including the honest 0 false accepts / 40 of 60
  critique-driven recoveries in the adversarial suite).
- **You** click final submit on Devpost; the assistant does not.
