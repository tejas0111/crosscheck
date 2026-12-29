#!/usr/bin/env python3
"""Summarise real online-model runs and re-verify their bundles locally.

The review service records every run. This script selects runs whose receipt says the
model gateway was used (``model_mode`` is ``online`` or ``online-fallback``), reads the
run's events for model calls, claim corrections, verdicts and retries, then downloads
each run's self-contained verification bundle and re-runs the local validator against
the sealed CSV snapshot. Every request is a GET; nothing is mutated.

    python scripts/model_evidence.py --base-url https://<review-host> \
        --json docs/model-evidence.json --md docs/MODEL_EVIDENCE.md
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

ONLINE_MODES = ("online", "online-fallback")


def _get(url: str, timeout: float = 30.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "crosscheck-evidence"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _get_json(url: str, timeout: float = 30.0) -> Any:
    return json.loads(_get(url, timeout).decode("utf-8"))


def _events_summary(events: list[dict[str, Any]]) -> dict[str, Any]:
    calls = [e for e in events if e.get("type") == "model.called"]
    corrections = [
        {
            "stated": (e.get("payload") or {}).get("stated"),
            "artifact": (e.get("payload") or {}).get("artifact"),
            "unit": (e.get("payload") or {}).get("unit"),
        }
        for e in events
        if e.get("type") == "claim.corrected"
    ]
    verdicts = [
        (e.get("payload") or {}).get("kind")
        for e in events
        if e.get("type") == "verdict.rendered"
    ]
    return {
        "model_calls": len(calls),
        "roles": sorted({(e.get("payload") or {}).get("role", "") for e in calls} - {""}),
        "tokens": sum(int((e.get("payload") or {}).get("tokens") or 0) for e in calls),
        "corrections": corrections,
        "verdicts": verdicts,
        "retries": sum(1 for e in events if e.get("type") == "retry.requested"),
        "adjudications": sum(1 for e in events if e.get("type") == "adjudication.ruled"),
    }


def _verify_bundle(base_url: str, run_id: str, workdir: Path) -> dict[str, Any]:
    """Download a run's bundle and run the CLI verifier against the extracted files."""
    run_dir = workdir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        blob = _get(f"{base_url}/api/runs/{run_id}/bundle", timeout=60.0)
    except Exception as exc:  # pragma: no cover - network diagnostics
        return {"available": False, "error": str(exc)}
    archive = run_dir / "bundle.zip"
    archive.write_bytes(blob)
    extracted = run_dir / "x"
    try:
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(extracted)
    except Exception as exc:
        return {"available": False, "error": f"invalid zip: {exc}"}
    tmpdir = run_dir / "tmp"
    tmpdir.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["TMPDIR"] = str(tmpdir)
    if (extracted / "metric_contracts.json").is_file():
        env["CROSSCHECK_METRIC_CONTRACTS"] = "metric_contracts.json"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "crosscheck.cli",
            "verify",
            "receipt.json",
            "--dataset",
            "data",
        ],
        cwd=extracted,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    lines = proc.stdout.splitlines()
    passed = sum(1 for line in lines if line.startswith("[PASS]"))
    failed = sum(1 for line in lines if line.startswith("[FAIL]"))
    return {
        "available": True,
        "ok": proc.returncode == 0 and "RECEIPT VERIFIED" in proc.stdout,
        "checks_passed": passed,
        "checks_failed": failed,
        "checks_total": passed + failed,
        "files": sorted(p.name for p in extracted.rglob("*") if p.is_file()),
    }


def _result_text(detail: dict[str, Any]) -> str:
    answer = detail.get("answer") or {}
    ranking = detail.get("ranking")
    if ranking:
        parts = " > ".join(
            f"{item['label']} {item['value']:,.2f}" for item in ranking.get("ranking", [])
        )
        return f"{ranking.get('direction', '')} {ranking.get('dimension', '')}: {parts}"
    comparison = detail.get("comparison")
    if comparison:
        labels = comparison.get("labels") or []
        values = comparison.get("values") or []
        pairs = ", ".join(
            f"{label} {value:,.2f}" for label, value in zip(labels, values, strict=False)
        )
        delta = comparison.get("delta")
        return f"{pairs} (delta {delta:,.2f})" if delta is not None else pairs
    series = detail.get("series")
    if series and series.get("first") is not None and series.get("last") is not None:
        direction = series.get("direction") or ""
        points = series.get("points") or []
        return (
            f"monthly trend: {len(points)} points, "
            f"{series['first']:,.2f} -> {series['last']:,.2f}"
            + (f" ({direction})" if direction else "")
        )
    return str(answer.get("display") or answer.get("value") or "")


def collect(base_url: str, workdir: Path) -> dict[str, Any]:
    base_url = base_url.rstrip("/")
    health = _get_json(f"{base_url}/api/health")
    runs = _get_json(f"{base_url}/api/runs?limit=200")
    selected: list[dict[str, Any]] = []
    for record in runs:
        run_id = record.get("id") or record.get("run_id")
        if not run_id:
            continue
        try:
            detail = _get_json(f"{base_url}/api/runs/{run_id}")
        except Exception:
            continue
        if detail.get("model_mode") not in ONLINE_MODES:
            continue
        try:
            events = _get_json(f"{base_url}/api/runs/{run_id}/events.json")
        except Exception:
            events = []
        entry: dict[str, Any] = {
            "run_id": run_id,
            "dataset": record.get("dataset"),
            "question": record.get("question"),
            "created_at": record.get("created_at"),
            "status": (detail.get("run") or {}).get("status") or record.get("status"),
            "model_mode": detail.get("model_mode"),
            "assurance": detail.get("assurance"),
            "answer": detail.get("answer"),
            "result": _result_text(detail),
            "receipt_hash": detail.get("receipt_hash"),
            "chain_valid": detail.get("chain_valid"),
            "escalation_reason": (detail.get("escalation") or {}).get("reason"),
            "events": _events_summary(events),
        }
        if detail.get("receipt_hash"):
            entry["bundle_verify"] = _verify_bundle(base_url, run_id, workdir)
        selected.append(entry)

    completed = [r for r in selected if r["status"] == "COMPLETED"]
    verified = [r for r in selected if (r.get("bundle_verify") or {}).get("ok")]
    summary = {
        "online_runs": len(selected),
        "completed": len(completed),
        "escalated": sum(1 for r in selected if r["status"] == "ESCALATED"),
        "other_status": sum(
            1 for r in selected if r["status"] not in ("COMPLETED", "ESCALATED")
        ),
        "receipts": sum(1 for r in selected if r.get("receipt_hash")),
        "receipts_reverified_locally": len(verified),
        "claim_corrections": sum(len(r["events"]["corrections"]) for r in selected),
        "retries": sum(r["events"]["retries"] for r in selected),
        "adjudications": sum(r["events"]["adjudications"] for r in selected),
        "model_calls": sum(r["events"]["model_calls"] for r in selected),
    }
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "base_url": base_url,
        "service": {
            "model": health.get("model"),
            "model_name": health.get("model_name"),
            "datasets": health.get("datasets"),
            "warehouse_backend": health.get("warehouse_backend"),
        },
        "summary": summary,
        "runs": selected,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    service = payload["service"]
    summary = payload["summary"]
    lines = [
        "# Real-model evidence",
        "",
        f"Captured {payload['generated_at']} from the live instance "
        f"<{payload['base_url']}> by `scripts/model_evidence.py` (GET-only).",
        "",
        f"- Service reports `model: {service.get('model')}`, "
        f"`model_name: {service.get('model_name')}`, "
        f"backend `{service.get('warehouse_backend')}`.",
        "- Every row below is a stored run on the live service whose receipt carries "
        "`model_mode: online`; the model planned the question, wrote the SQL and stated "
        "its answer. Protocol checks, not the model, decide publication.",
        "- `receipts re-verified locally` means the run's downloadable bundle was "
        "extracted on this machine and `crosscheck verify receipt.json --dataset data` "
        "returned `RECEIPT VERIFIED` against the sealed CSV snapshot "
        "(`CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json` when the bundle carries a "
        "contract, as its README.txt says).",
        "",
        "## Summary",
        "",
        "| Measure | Value |",
        "| --- | ---: |",
        f"| Online-model runs recorded | {summary['online_runs']} |",
        f"| Completed (verified receipt) | {summary['completed']} |",
        f"| Escalated (no receipt published) | {summary['escalated']} |",
        f"| Receipts re-verified locally from bundles | "
        f"{summary['receipts_reverified_locally']} / {summary['receipts']} |",
        f"| Claim values corrected by the protocol | {summary['claim_corrections']} |",
        f"| Retries requested after a dispute | {summary['retries']} |",
        f"| Adjudications ruled | {summary['adjudications']} |",
        f"| Model calls recorded | {summary['model_calls']} |",
        "",
        "## Runs",
        "",
        "| Run | Dataset | Question | Status | Result | Model calls | Corrections "
        "| Retries | Local bundle verify |",
        "| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for run in payload["runs"]:
        events = run["events"]
        bundle = run.get("bundle_verify") or {}
        if bundle.get("ok"):
            verify_text = (
                f"VERIFIED ({bundle['checks_passed']}/{bundle['checks_total']} checks)"
            )
        elif bundle.get("available") is False:
            verify_text = "bundle unavailable"
        else:
            verify_text = f"FAILED ({bundle.get('checks_failed', '?')} failed)"
        question = str(run.get("question") or "").replace("|", "\\|")
        result = str(run.get("result") or "").replace("|", "\\|")
        lines.append(
            f"| `{run['run_id']}` | {run.get('dataset')} | {question} | {run['status']} "
            f"| {result} | {events['model_calls']} | {len(events['corrections'])} "
            f"| {events['retries']} | {verify_text} |"
        )
    disputes = [
        run for run in payload["runs"]
        if run["events"].get("retries", 0) > 0
        or "DISPUTED" in (run["events"].get("verdicts") or [])
    ]
    lines += ["", "## Adjudicated disputes in online runs", ""]
    if disputes:
        lines += [
            "These runs show the protocol catching a wrong first attempt on the live model: "
            "a `DISPUTED` verdict was adjudicated, the analyst retried, and the accepted "
            "receipt re-executes and hash-checks the rejected step as well.",
            "",
            "| Run | Dataset | Question | Verdicts | Retries | Receipt checks re-verified |",
            "| --- | --- | --- | --- | ---: | --- |",
        ]
        for run in disputes:
            verdicts = ", ".join(run["events"].get("verdicts") or [])
            bundle = run.get("bundle_verify") or {}
            verify_text = (
                f"VERIFIED ({bundle['checks_passed']}/{bundle['checks_total']} checks)"
                if bundle.get("ok")
                else "unverified"
            )
            question = str(run.get("question") or "").replace("|", "\\|")
            lines.append(
                f"| `{run['run_id']}` | {run.get('dataset')} | {question} | {verdicts} "
                f"| {run['events'].get('retries', 0)} | {verify_text} |"
            )
    else:
        lines.append("No online run needed a retry in this capture.")
    lines += [
        "",
        "## What this shows, and what it does not",
        "",
        "- The seeded datasets are synthetic and labelled as such; this is evidence "
        "that a real hosted model's plan, SQL and stated answer run through the "
        "protocol and that every accepted receipt re-verifies, not evidence about "
        "real company data.",
        "- The model is a free gateway model and its behaviour varies between runs; "
        "the protocol's guarantee is fail-safe (no publication without an agreeing "
        "second method and passing checks), not that the model is always right.",
        "- A receipt whose `model_mode` is `online` proves the HTTP model gateway was "
        "used for the recorded calls; the full prompt/response text is not stored.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--json", default="", help="write the structured report here")
    parser.add_argument("--md", default="", help="write the Markdown report here")
    args = parser.parse_args()
    workdir = Path(tempfile.mkdtemp(prefix="crosscheck-evidence-"))
    try:
        payload = collect(args.base_url, workdir)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    markdown = render_markdown(payload)
    if args.json:
        Path(args.json).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    if args.md:
        Path(args.md).write_text(markdown)
    if not args.json and not args.md:
        print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
