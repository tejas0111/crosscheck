"""Self-contained verification bundles: receipt + dataset CSVs + metric contract.

An auditor should not have to reconstruct which CSV snapshot or custom contract a
receipt was issued against. This module packages everything `crosscheck verify`
needs for one run into a single zip (plus a short README with the exact command).
"""

from __future__ import annotations

import html
import io
import json
import tempfile
import zipfile
from pathlib import Path

from .dataset import Dataset
from .metric_contracts import raw_contract
from .models import Receipt
from .tolerance import DEFAULT_TOLERANCE, TolerancePolicy


def verification_command(receipt: Receipt) -> str:
    """Command an auditor runs from an extracted bundle to re-verify this receipt."""
    contract_env = (
        "CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json "
        if raw_contract(receipt.metric) is not None
        else ""
    )
    oracle_env = "CROSSCHECK_ORACLE_DATASET=oracle " if receipt.oracle_sha256 else ""
    tolerance_env = ""
    if receipt.tolerance:
        try:
            policy = TolerancePolicy.from_dict(receipt.tolerance)
        except ValueError:
            policy = DEFAULT_TOLERANCE
        if policy != DEFAULT_TOLERANCE:
            tolerance_env = (
                f"CROSSCHECK_ABS_TOLERANCE={policy.abs_tolerance!r} "
                f"CROSSCHECK_REL_TOLERANCE_BPS={policy.rel_tolerance_bps!r} "
            )
    return (
        f"{contract_env}{oracle_env}{tolerance_env}"
        f"crosscheck verify receipt.json --dataset data"
    )


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _step_rows(steps: list) -> str:
    if not steps:
        return '<tr><td colspan="4" class="muted">none</td></tr>'
    rows = []
    for step in steps:
        rows.append(
            "<tr>"
            f"<td><code>{_e(step.method)}</code></td>"
            f"<td>{_e(step.claim)}</td>"
            f"<td class=\"num\">{float(step.value):,.2f}</td>"
            f"<td><code>{_e(step.artifact_sha256[:16])}...</code></td>"
            "</tr>"
        )
    return "".join(rows)


def render_report_html(receipt: Receipt, verify_command: str) -> str:
    """Human-readable, self-contained audit report for a verification bundle.

    All receipt values are escaped: the question comes from user input. The report
    is a summary only; `crosscheck verify` against the sealed data is authoritative.
    """
    answer = receipt.answer
    signature = (
        f"{receipt.signature_algorithm or 'signed'} signature attached"
        if receipt.signature
        else "unsigned checksum-only receipt (no issuer signature)"
    )
    rulings = (
        "".join(
            "<tr>"
            f"<td><code>{_e(r.culprit)}</code></td>"
            f"<td>{'yes' if r.actionable else 'no'}</td>"
            f"<td>{_e(r.critique)}</td>"
            "</tr>"
            for r in receipt.rulings
        )
        or '<tr><td colspan="3" class="muted">none (accepted first attempt)</td></tr>'
    )
    filters = json.dumps(receipt.filters, sort_keys=True) if receipt.filters else "—"
    oracle = (
        f"<tr><th>Oracle SHA-256</th><td><code>{_e(receipt.oracle_sha256)}</code></td></tr>"
        if receipt.oracle_sha256
        else ""
    )
    external = (
        "<tr><th>External truth</th><td><code>{}</code></td></tr>".format(
            "present (independent oracle or operator control total)"
            if receipt.effective_external_truth
            else "same-snapshot only"
        )
    )
    control = (
        "<tr><th>Control total</th>"
        f"<td class=\"num\">{receipt.reconciliation_expected:,.2f}</td></tr>"
        if receipt.reconciliation_expected is not None
        else ""
    )
    tolerance_row = ""
    if receipt.tolerance:
        try:
            tolerance_row = (
                "<tr><th>Tolerance</th>"
                f"<td>{_e(TolerancePolicy.from_dict(receipt.tolerance).describe())}</td></tr>"
            )
        except ValueError:
            tolerance_row = (
                "<tr><th>Tolerance</th><td>invalid sealed policy "
                f"<code>{_e(receipt.tolerance)}</code></td></tr>"
            )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Crosscheck audit report - {_e(receipt.run_id)}</title>
<style>
:root {{
  --ink:#16130f; --paper:#f7f3ec; --rule:#cfc7ba; --ok:#1e5b45;
  --bad:#b23a22; --muted:#6d6257;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--paper); color:var(--ink);
  font:15px/1.5 Georgia, "Times New Roman", serif; }}
main {{ max-width:920px; margin:0 auto; padding:36px 22px 64px; }}
.eyebrow {{ font:700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
  letter-spacing:.12em; text-transform:uppercase; color:var(--muted); }}
h1 {{ font-size:clamp(1.8rem,5vw,3rem); line-height:1.05; margin:8px 0 6px; }}
h2 {{ font-size:1.1rem; margin:30px 0 8px; border-bottom:1px solid var(--rule);
  padding-bottom:5px; }}
.answer {{ font:700 clamp(2rem,7vw,3.6rem)/1.1 Georgia, serif; margin:14px 0 4px; }}
.stamp {{ display:inline-block; border:2px solid var(--ok); color:var(--ok);
  padding:3px 10px; border-radius:4px; font:700 12px/1.4 ui-monospace, monospace;
  letter-spacing:.08em; text-transform:uppercase; transform:rotate(-1.5deg); }}
table {{ width:100%; border-collapse:collapse; margin-top:8px; font-size:14px; }}
th, td {{ text-align:left; vertical-align:top; padding:7px 8px; border-bottom:1px solid var(--rule);
  overflow-wrap:anywhere; }}
th {{ width:34%; font:600 12px/1.4 ui-monospace, monospace; color:var(--muted); }}
td.num {{ text-align:right; font-family:ui-monospace, monospace; white-space:nowrap; }}
code {{ font:12.5px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; }}
.muted {{ color:var(--muted); }}
pre {{ background:#fffaf0; border:1px solid var(--rule); border-radius:8px; padding:12px;
  overflow-x:auto; font:12.5px/1.5 ui-monospace, monospace; }}
footer {{ margin-top:34px; color:var(--muted); font-size:13px; }}
@media print {{ body {{ background:#fff; }} main {{ padding:0; }} }}
</style>
<link rel="icon" href="data:,">
</head>
<body>
<main>
<div class="eyebrow">Crosscheck · audit report</div>
<h1>{_e(answer.display)}</h1>
<div class="stamp">Verified answer · attempt {_e(answer.attempts)}</div>
<p>{_e(receipt.question)}</p>

<h2>Evidence</h2>
<table>
<tr><th>Run</th><td><code>{_e(receipt.run_id)}</code></td></tr>
<tr><th>Dataset</th><td>{_e(receipt.dataset)} · <code>{_e(receipt.dataset_sha256)}</code></td></tr>
<tr><th>Metric</th><td><code>{_e(receipt.metric or 'legacy receipt')}</code></td></tr>
<tr><th>Filters</th><td><code>{_e(filters)}</code></td></tr>
<tr><th>Model mode</th><td><code>{_e(receipt.model_mode or 'offline-policy')}</code></td></tr>
<tr><th>Assurance</th><td><code>{_e(receipt.assurance or 'same-snapshot')}</code></td></tr>
{oracle}{external}{control}{tolerance_row}
<tr><th>Receipt SHA-256</th><td><code>{_e(receipt.receipt_hash)}</code></td></tr>
<tr><th>Signature</th><td>{_e(signature)}</td></tr>
<tr><th>Definition</th><td><code>{_e(receipt.definition or '—')}</code></td></tr>
</table>

<h2>Accepted methods (must agree)</h2>
<table><tr><th>Method</th><th>Claim</th><th class="num">Value</th><th>Artifact SHA</th></tr>
{_step_rows(receipt.steps)}
</table>

<h2>Rejected attempt (re-executed by verification)</h2>
<table><tr><th>Method</th><th>Claim</th><th class="num">Value</th><th>Artifact SHA</th></tr>
{_step_rows(receipt.rejected_steps)}
</table>

<h2>Adjudicator ruling</h2>
<table><tr><th>Culprit</th><th>Actionable</th><th>Critique</th></tr>{rulings}</table>

<h2>Reproduce it yourself</h2>
<pre>{_e(verify_command)}</pre>
<footer>This report is a human-readable summary of the sealed receipt. The authoritative
check re-executes both methods against the bundled dataset snapshot; run the command above
from the extracted bundle directory. No network, model key or run database is required.</footer>
</main>
</body>
</html>
"""


def verification_bundle(
    receipt: Receipt, dataset: Dataset, oracle: Dataset | None = None
) -> bytes:
    """Return zip bytes: receipt.json, data/*.csv, optional contract/oracle, README."""
    if dataset.sha256() != receipt.dataset_sha256:
        raise ValueError("dataset snapshot does not match the receipt's dataset hash")
    if receipt.oracle_sha256 and (
        oracle is None or oracle.sha256() != receipt.oracle_sha256
    ):
        raise ValueError("receipt binds an independent oracle dataset; pass it to bundle")
    raw = raw_contract(receipt.metric)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "receipt.json",
            json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        )
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            dataset.write_csvs(data_dir)
            for path in sorted(data_dir.glob("*.csv")):
                archive.write(path, f"data/{path.name}")
        if raw is not None:
            archive.writestr(
                "metric_contracts.json",
                json.dumps({"metrics": [raw]}, indent=2, sort_keys=True) + "\n",
            )
        if receipt.oracle_sha256 and oracle is not None:
            with tempfile.TemporaryDirectory() as tmp:
                oracle_dir = Path(tmp) / "oracle"
                oracle.write_csvs(oracle_dir)
                for path in sorted(oracle_dir.glob("*.csv")):
                    archive.write(path, f"oracle/{path.name}")
        oracle_note = (
            "The oracle/ folder is the independent oracle dataset the receipt bound\n"
            "(CROSSCHECK_ORACLE_DATASET=oracle); verification checks oracle.present and\n"
            "oracle.source-agrees against it.\n"
            if receipt.oracle_sha256
            else ""
        )
        verify_command = verification_command(receipt)
        readme = (
            f"Crosscheck verification bundle - run {receipt.run_id}\n"
            f"metric: {receipt.metric or '(legacy receipt)'}\n"
            f"dataset sha256: {receipt.dataset_sha256}\n"
            f"receipt sha256: {receipt.receipt_hash}\n"
            "\n"
            "Open report.html in a browser for a human-readable audit report.\n"
            "\n"
            "Unzip this archive, then from the extracted directory run:\n"
            "\n"
            f"  {verify_command}\n"
            "\n"
            "Expected result: RECEIPT VERIFIED. The data/ folder is the immutable dataset\n"
            "snapshot sealed by the receipt; verification re-executes both the accepted and\n"
            "rejected derivations. No network, model key or run database is required.\n"
            + oracle_note
            + "For a hosted receipt signed with the service key, the bundled public key is\n"
            "used automatically; for a custom signing key set CROSSCHECK_RECEIPT_KEY.\n"
        )
        archive.writestr("report.html", render_report_html(receipt, verify_command))
        archive.writestr("README.txt", readme)
    return buffer.getvalue()
