#!/usr/bin/env python3
"""Summarise real online-model runs and re-verify their bundles locally.

Select top-level online runs using receipt mode, configured model or logged calls.
Include receiptless outcomes and verify only issued receipts against their sealed
CSV snapshots. Every service request is a GET.

    python scripts/model_evidence.py --base-url https://<review-host> \
        --json top-level-evidence.json --md docs/MODEL_EVIDENCE.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any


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


def _derive_model_mode(detail: dict[str, Any], record: dict[str, Any], calls: int) -> str:
    """Prefer explicit receipt provenance, including offline mode, over configuration."""
    mode = detail.get("model_mode")
    if mode in ("online", "online-fallback", "offline-policy"):
        return str(mode)
    config = record.get("config") or (detail.get("run") or {}).get("config")
    model = config.get("model") if isinstance(config, dict) else None
    if isinstance(model, str) and model.strip():
        return "offline-policy" if model.strip() == "offline-policy" else "online"
    return "online" if calls else "offline-policy"


def _read_events(url: str) -> dict[str, Any] | None:
    try:
        events = _get_json(url)
        if not isinstance(events, list) or not all(
            isinstance(event, dict)
            and isinstance(event.get("type"), str)
            and isinstance(event.get("payload", {}), dict)
            for event in events
        ):
            return None
        return _events_summary(events)
    except (OSError, ValueError, TypeError, OverflowError):
        return None


def collect(base_url: str, workdir: Path) -> dict[str, Any]:
    base_url = base_url.rstrip("/")
    health = _get_json(f"{base_url}/api/health")
    runs = _get_json(f"{base_url}/api/runs?limit=200")
    selected: list[dict[str, Any]] = []
    children = offline = missing_events = 0
    for record in runs:
        run_id = record.get("id") or record["run_id"]
        if re.search(r"-p[0-9]+$", run_id):
            children += 1
            continue
        url = f"{base_url}/api/runs/{run_id}"
        detail = _get_json(url)
        events = _read_events(f"{url}/events.json")
        if events is None:
            missing_events += 1
        mode = _derive_model_mode(detail, record, events["model_calls"] if events else 0)
        if mode == "offline-policy":
            offline += 1
            continue
        entry: dict[str, Any] = {
            "run_id": run_id,
            "dataset": record.get("dataset"),
            "question": record.get("question"),
            "created_at": record.get("created_at"),
            "status": (detail.get("run") or {}).get("status") or record.get("status"),
            "model_mode": mode,
            "assurance": detail.get("assurance"),
            "answer": detail.get("answer"),
            "result": _result_text(detail),
            "receipt_hash": detail.get("receipt_hash"),
            "chain_valid": detail.get("chain_valid"),
            "escalation_reason": (detail.get("escalation") or {}).get("reason"),
            "events": events or _events_summary([]),
            "events_available": events is not None,
        }
        if detail.get("receipt_hash"):
            entry["bundle_verify"] = _verify_bundle(base_url, run_id, workdir)
        selected.append(entry)

    summary = {
        "records": len(runs),
        "children": children,
        "offline_or_unclassified": offline,
        "missing_events": missing_events,
        "online_runs": len(selected),
        "completed": sum(1 for r in selected if r["status"] == "COMPLETED"),
        "escalated": sum(1 for r in selected if r["status"] == "ESCALATED"),
        "other_status": sum(
            1 for r in selected if r["status"] not in ("COMPLETED", "ESCALATED")
        ),
        "receipts": sum(1 for r in selected if r.get("receipt_hash")),
        "receipts_reverified_locally": sum(
            1 for r in selected if r.get("bundle_verify", {}).get("ok")
        ),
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
        "- Selection uses receipt mode (`online` or `online-fallback`) when available, "
        "then the configured model, then `model.called` events. An explicit `offline-policy` "
        "mode or, absent a mode, an `offline-policy` configuration excludes the run. "
        "Configuration alone does not establish that a call occurred.",
        "- `receipts re-verified locally` means the run's downloadable bundle was "
        "extracted on this machine and `crosscheck verify receipt.json --dataset data` "
        "returned `RECEIPT VERIFIED` against the sealed CSV snapshot "
        "(`CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json` when the bundle carries a "
        "contract, as its README.txt says).",
        "",
        "## Coverage",
        "",
        f"**{summary['online_runs']} top-level online-model runs**: "
        f"{summary['completed']} completed, {summary['escalated']} escalated, "
        f"{summary.get('other_status', 0)} other. Receiptless outcomes count toward coverage.",
        "",
    ]
    if "records" in summary:
        lines += [
            f"`/api/runs?limit=200` returned {summary['records']} records. Excluded: "
            f"{summary['children']} `-pN` children and {summary['offline_or_unclassified']} "
            "top-level runs classified as `offline-policy` (the default without online evidence). "
            "Event counts cover only the selected top-level IDs.",
            "",
        ]
    if summary.get("missing_events"):
        lines += [
            f"Event logs unavailable for {summary['missing_events']} top-level runs. "
            "Event totals and selection by event activity may be incomplete.",
            "",
        ]
    lines += [
        "## Summary",
        "",
        "| Measure | Value |",
        "| --- | ---: |",
        f"| Online-model runs recorded | {summary['online_runs']} |",
        f"| Completed | {summary['completed']} |",
        f"| Escalated | {summary['escalated']} |",
        f"| Other status | {summary.get('other_status', 0)} |",
        f"| Receipts | {summary['receipts']} |",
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
        elif not run.get("receipt_hash"):
            verify_text = "no receipt"
        elif bundle.get("available") is False:
            verify_text = "bundle unavailable"
        else:
            verify_text = f"FAILED ({bundle.get('checks_failed', '?')} failed)"
        question = str(run.get("question") or "").replace("|", "\\|")
        result = str(run.get("result") or run.get("escalation_reason") or "")
        result = result.replace("|", "\\|")
        counts = f"{events['model_calls']} | {len(events['corrections'])} | {events['retries']}"
        if not run.get("events_available", True):
            counts = "unavailable | — | —"
        lines.append(
            f"| `{run['run_id']}` | {run.get('dataset')} | {question} | {run['status']} "
            f"| {result} | {counts} | {verify_text} |"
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
        "- The seeded datasets are synthetic. This is a snapshot of retained runs, "
        "not evidence about real company data or a benchmark of model accuracy.",
        "- Bundle verification measures receipt replay, not the success rate of requests.",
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
