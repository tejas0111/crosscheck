# Release handoff (user-only steps)

The assistant never pushes, uploads credentials, or clicks final submit. These are
the exact steps to turn the verified local build into a filed Devpost submission.
Every command below avoids printing secrets.

## 1. Publish the repository (done)

The repository is public at https://github.com/tejas0111/crosscheck and the static
GitHub Pages site is https://tejas0111.github.io/crosscheck/ (workflow
`.github/workflows/pages.yml`, built by `scripts/build_pages.py`). The local git bundle
remains at `/data/workspace/crosscheck.bundle` for offline handoff.

Original commands (for a fresh mirror):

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

The repository and Pages fields are filled in `submission/SUBMISSION.md`; push a
commit to `master` or dispatch the Deploy GitHub Pages workflow to redeploy.

## 2. Host the demo video

Upload `docs/demo/crosscheck-walkthrough.mp4` (**2:07 technical walkthrough**, 126.9 s,
inside the event's 2-4 minute target per the live `/resources` page) to YouTube or Vimeo
as **Public or Unlisted**, then paste that URL into `submission/SUBMISSION.md` and the
Devpost **Video URL** field. Optionally upload `docs/demo/crosscheck-demo.mp4` (80.0 s
live free-model hero cut) as a supplemental video; the 66.7 s short cut is in
`docs/demo/crosscheck-demo-60s.mp4`. YouTube/Vimeo is required by the event resources
page (self-hosted MP4s on Pages are mirrors only). Captions
(`docs/demo/crosscheck-walkthrough.srt`, `docs/demo/crosscheck-demo.srt`, `.vtt`) and
transcripts are included.

Before submitting, also confirm **eligibility**: the live hackathon overview says
"Students only" and "Companies/professional organizations excluded from participation"
(the `/rules` page is silent and forum questions are unanswered); email
`zyrelyx@gmail.com` if there is any doubt.

## 3. Live model status (done via a free provider; OpenRouter optional)

A real free-model run is already live and recorded (`run_31960e12fefa`,
`run_df2f458bffea`; `docs/ONLINE_DEMO.md`). The live service runs on the temporary
review sandbox with `model_mode: online`, model `cheaperinference/beam-contributor`.
To reproduce with another OpenAI-compatible free model (`scripts/live_model_demo.py`),
never commit the key:

```bash
export CROSSCHECK_MODEL_BASE_URL=https://openrouter.ai/api/v1
export CROSSCHECK_MODEL_API_KEY=...     # or OPENROUTER_API_KEY; never printed or committed
export CROSSCHECK_MODEL=google/gemma-4-31b-it:free
export CROSSCHECK_MODEL_FALLBACK=none   # refuse instead of silently using the offline policy
python scripts/live_model_demo.py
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
