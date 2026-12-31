"""Command line interface.

    crosscheck run "What was net revenue in Q3 for enterprise customers?"
    crosscheck verify receipt.json --dataset data/demo
    crosscheck serve --port 8000
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from contextlib import suppress
from dataclasses import asdict, replace
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from .agents.planner import is_comparison_question
from .config import Settings, scope_db_path
from .dataset import Dataset, load_dataset, load_dataset_or_demo
from .events import EventStore
from .models import Receipt
from .orchestrator import Orchestrator
from .receipts import Check, verify_receipt
from .store import RunStore


def _dataset(path: str | None, settings: Settings | None = None) -> Dataset:
    settings = settings or Settings()
    if settings.postgres_dsn:
        snapshot = settings.load_postgres_snapshot()
        if snapshot is not None:
            return snapshot
    if settings.duckdb_path:
        from .duckdb_backend import DuckDBBackend

        with DuckDBBackend(settings.duckdb_path) as backend:
            return backend.snapshot()
    if path is not None:
        return load_dataset_or_demo(Path(path))
    return load_dataset_or_demo()


def _backend_label(settings: Settings) -> str:
    if settings.postgres_dsn:
        return "postgres"
    if settings.duckdb_path:
        return "duckdb"
    return "sqlite"


def _print_assurance(receipt: Receipt | None) -> None:
    assurance = receipt.assurance if receipt else None
    external = receipt.effective_external_truth if receipt else False
    mode = receipt.model_mode if receipt else None
    print(
        f"assurance: {assurance or 'same-snapshot'} "
        f"· external_truth: {external} "
        f"· model_mode: {mode or 'offline-policy'}"
    )


def _fmt_amount(value: float, unit: str) -> str:
    sign = "-" if value < 0 else ""
    amount = abs(float(value))
    if unit == "USD":
        return f"{sign}${amount:,.2f}"
    if unit == "%":
        return f"{sign}{amount:,.2f}%"
    if unit:
        return f"{sign}{amount:,.2f} {unit}"
    return f"{sign}{amount:,.2f}"


def _fmt_delta(value: float, unit: str) -> str:
    if unit == "%":
        sign = "+" if value > 0 else "-" if value < 0 else ""
        return f"{sign}{abs(float(value)):,.2f} pp"
    return _fmt_amount(value, unit)


def _effective_db(args: argparse.Namespace, settings: Settings) -> str:
    """Resolve --db (or CROSSCHECK_DB) and apply the workspace namespace once."""
    explicit = str(getattr(args, "db", "") or "")
    if explicit:
        return scope_db_path(explicit, settings.workspace)
    return settings.workspace_db_path


def _run(args: argparse.Namespace) -> int:
    base = _settings_with_flags(args)
    dataset = _dataset(args.dataset, base)
    settings = base.ensure_duckdb(dataset)
    db_path = _effective_db(args, base)
    events = EventStore(db_path)
    runs = RunStore(db_path)
    orchestrator = Orchestrator(settings, events, runs)
    if not args.json:
        print(f"backend: {_backend_label(settings)}", file=sys.stderr)
    question = args.question
    if len(question) < 8:
        print(
            f"error: question must be at least 8 characters (got {len(question)})",
            file=sys.stderr,
        )
        return 2
    outcomes = orchestrator.start_all(question, dataset, pace_ms=args.pace_ms)
    comparison = None
    if is_comparison_question(question):
        comparison = next((
            e.payload for e in events.read(outcomes[0].run_id) if e.type == "comparison.computed"
        ), None)
        if comparison is None:
            # Do not expose a lone verified period, even in receipt-only mode.
            outcomes = [o for o in outcomes if o.answer is None and o.receipt is None]
            if not outcomes:
                print(json.dumps({"status": "FAILED", "answer": None}) if args.json
                      else "Comparison unavailable - no answer published.")
                return 1

    if args.json:
        receipts = [o.receipt.model_dump() for o in outcomes if o.receipt is not None]
        if not receipts:
            payload: dict[str, object] = {"status": outcomes[-1].status.value, "answer": None}
            for event in reversed(events.read(outcomes[-1].run_id)):
                if event.type == "run.escalated":
                    payload["escalation"] = event.payload
                    break
                if event.type == "run.failed":
                    payload["failure"] = event.payload
                    break
            print(json.dumps(payload, indent=2))
            return 1
        # Sealed multi-part summary events are derived metadata (covered by the
        # run's event chain, not by each receipt hash); attach them for JSON users.
        derived: dict[str, object] = {}
        for event in events.read(outcomes[0].run_id):
            if event.type in {"ranking.computed", "comparison.computed", "series.computed"}:
                derived[event.type.split(".", 1)[0]] = event.payload
        if derived:
            for receipt_dict in receipts:
                receipt_dict["derived"] = derived
        print(json.dumps(receipts[0] if len(receipts) == 1 else receipts, indent=2))
        return 0

    series = None
    ranking_payload = None
    multi = len(outcomes) > 1
    for index, outcome in enumerate(outcomes, 1):
        run_events = events.read(outcome.run_id)
        filters = outcome.receipt.filters if outcome.receipt else {}
        for event in run_events:
            if event.type == "plan.created" and not filters:
                filters = event.payload["plan"]["sub_questions"][0]["filters"]
            if event.type in {"run.status", "verdict.rendered", "adjudication.ruled"}:
                summary = (
                    event.payload.get("status")
                    or event.payload.get("kind")
                    or event.payload.get("culprit")
                )
                print(f"  {event.seq:>2} {event.type:<20} {summary}", file=sys.stderr)
        if outcome.answer is not None:
            label = (
                f"Verified answer (part {index}/{len(outcomes)})"
                if multi
                else "Verified answer"
            )
            print(f"\n{label}: {outcome.answer.display}")
            print(f"Attempts: {outcome.answer.attempts}")
            if outcome.receipt is not None:
                print(f"Receipt: {outcome.receipt.receipt_hash}")
        else:
            reason = next(
                (
                    event.payload.get("reason", "")
                    for event in run_events
                    if event.type == "run.escalated"
                ),
                "",
            )
            print(f"\nEscalated to a human (status {outcome.status.value}) - no answer published.")
            if reason:
                print(f"Why: {reason}")
        if filters.get("start") or filters.get("end"):
            print(f"period: {filters.get('start', '')}..{filters.get('end', '')}")
        elif (
            outcome.answer is not None
            and outcome.receipt is not None
            and outcome.receipt.metric != "mrr"
        ):
            print("period: all dates in dataset (unscoped)")
        _print_assurance(outcome.receipt)
        for event in run_events:
            if event.type == "series.computed":
                series = event.payload
            if event.type == "ranking.computed":
                ranking_payload = event.payload
    fallback_unit = outcomes[0].answer.unit if outcomes[0].answer else ""
    if ranking_payload is not None:
        rows = ranking_payload["ranking"]
        ranking_unit = ranking_payload.get("unit") or fallback_unit
        print("ranking: " + " · ".join(
            f"{index}. {row['label']}: "
            f"{_fmt_amount(row['value'], ranking_unit)} ({row['run_id']})"
            for index, row in enumerate(rows, 1)
        ))
    if series:
        year, change, pct = series["year"], series["change"], series["pct_change"]
        unit = series.get("unit") or fallback_unit
        sign = "+" if change > 0 else ""
        change_txt = (
            _fmt_delta(change, unit) if unit == "%" else f"{sign}{_fmt_amount(change, unit)}"
        )
        percent = f", {pct:+.2f}%" if pct is not None else ""
        print(f"series: Jan {year} {_fmt_amount(series['first'], unit)} -> "
              f"Dec {year} {_fmt_amount(series['last'], unit)} "
              f"(change {change_txt}{percent})")
    if comparison:
        first, second = comparison["labels"]
        a, b = comparison["values"]
        pct = comparison["pct_change"]
        unit = comparison.get("unit") or fallback_unit
        percent = f", {pct:.2f}%" if pct is not None else ""
        print(f"comparison: {first} {_fmt_amount(a, unit)} -> "
              f"{second} {_fmt_amount(b, unit)} "
              f"(change {_fmt_delta(comparison['delta'], unit)}{percent})")
    return 0 if all(o.answer is not None for o in outcomes) else 2


def _verification_json(receipt: Receipt, checks: list[Check], ok: bool) -> dict[str, object]:
    return {
        "ok": ok,
        "receipt_hash": receipt.receipt_hash,
        "run_id": receipt.run_id,
        "assurance": receipt.assurance,
        "external_truth": receipt.effective_external_truth,
        "model_mode": receipt.model_mode,
        "checks": [asdict(check) for check in checks],
    }


def _verification_settings(args: argparse.Namespace) -> Settings | None:
    base = _settings_with_flags(args)
    from .metric_contracts import ContractError, load_configured_contracts

    try:
        load_configured_contracts(base)
    except ContractError as exc:
        print(f"Cannot load metric contracts: {exc}", file=sys.stderr)
        return None
    return base


def _verify_refusal_record(payload: dict[str, object], args: argparse.Namespace) -> int:
    from .config import bundled_receipt_public_key
    from .models import RefusalRecord
    from .refusals import verify_refusal

    try:
        record = RefusalRecord.model_validate(payload)
    except ValidationError as exc:
        error = exc.errors()[0]
        field = ".".join(map(str, error["loc"]))
        print(f"Invalid refusal record ({field}): {error['msg']}", file=sys.stderr)
        return 1
    base = _verification_settings(args)
    if base is None:
        return 1
    key = base.receipt_key or bundled_receipt_public_key()
    checks = verify_refusal(record, key=key, require_signature=bool(base.receipt_key))
    if getattr(args, "db", ""):
        from .events import EventStore
        from .models import sha256_text
        from .store import substantive_events

        db_path = _effective_db(args, base)
        log = EventStore(db_path).read(record.run_id)
        if not log:
            checks.append(
                Check("events_hash", False, f"no events for run {record.run_id} in {db_path}")
            )
        else:
            expected = sha256_text("".join(e.hash for e in substantive_events(log)))
            checks.append(
                Check(
                    "events_hash",
                    expected == record.events_hash,
                    f"record binds event chain {record.events_hash[:16]}...",
                )
            )
    ok = all(check.ok for check in checks)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": ok,
                    "kind": "refusal",
                    "record_hash": record.record_hash,
                    "run_id": record.run_id,
                    "signature_algorithm": record.signature_algorithm,
                    "checks": [asdict(check) for check in checks],
                },
                indent=2,
            )
        )
    else:
        for check in checks:
            print(check.line())
        print("This record documents a refused run; it certifies no answer.")
        if not record.signature:
            print("NOTE unsigned refusal: the seal is a checksum; no issuer signature is attached.")
        print("\nREFUSAL RECORD VERIFIED" if ok else "\nREFUSAL RECORD INVALID")
    return 0 if ok else 1


def _verify(args: argparse.Namespace) -> int:
    try:
        payload = json.loads(Path(args.receipt).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"Cannot read receipt JSON from {args.receipt}: {exc}", file=sys.stderr)
        return 1
    if isinstance(payload, dict) and payload.get("kind") == "refusal":
        return _verify_refusal_record(payload, args)

    batch = isinstance(payload, list)
    items = payload if batch else [payload]
    if not items:
        print("Receipt array must not be empty", file=sys.stderr)
        return 1
    receipts = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            print(f"Receipt {index} must be a JSON object", file=sys.stderr)
            return 1
        try:
            receipts.append(Receipt.model_validate(item))
        except ValidationError as exc:
            error = exc.errors()[0]
            field = ".".join(map(str, error['loc']))
            print(f"Invalid receipt {index} ({field}): {error['msg']}", file=sys.stderr)
            return 1

    base = _verification_settings(args)
    if base is None:
        return 1
    dataset = _dataset(args.dataset, base)
    total = len(receipts)
    db_path = _effective_db(args, base) if getattr(args, "db", "") else ""
    events = EventStore(db_path) if db_path else None
    runs = RunStore(db_path) if db_path else None
    verified = 0
    results = []
    for index, receipt in enumerate(receipts, 1):
        if batch and not args.json:
            print(f"receipt {index}/{total} {receipt.run_id}")
        checks = _verify_one(receipt, base, dataset, events)
        if runs is not None:
            stored = runs.get_receipt(receipt.run_id)
            checks.append(Check(
                "stored",
                stored is not None and stored.receipt_hash == receipt.receipt_hash,
                f"the run's stored receipt is "
                f"{stored.receipt_hash[:16] + '...' if stored else 'missing'}",
            ))
        ok = all(c.ok for c in checks)
        verified += ok
        if args.json:
            results.append(_verification_json(receipt, checks, ok))
            continue
        for check in checks:
            print(check.line())
        _print_assurance(receipt)
        if events is None and not receipt.signature:
            print(
                "NOTE unsigned receipt: data and methods verified; issuer/correction "
                "provenance is not authenticated. Pass --db for the event chain or use "
                "a signed hosted receipt."
            )

    if args.json:
        summary = {
            "ok": verified == total, "count": total, "verified": verified, "receipts": results,
        }
        print(json.dumps(summary if batch else results[0]))
        return 0 if verified == total else 1
    if verified == total:
        print("\nRECEIPT VERIFIED" + (f" ({verified}/{total} receipts)" if batch else ""))
        return 0
    print("\nRECEIPT INVALID" + (f" ({verified}/{total} receipts verified)" if batch else ""))
    return 1


def _verify_one(
    receipt: Receipt, base: Settings, dataset: Dataset, events: EventStore | None,
) -> list[Check]:
    from .snapshots import load_snapshot

    if dataset.sha256() != receipt.dataset_sha256:
        snapshot = load_snapshot(base.workspace_data_dir, receipt.dataset_sha256)
        if snapshot is not None:
            dataset = snapshot
    settings = base.ensure_duckdb(dataset)
    sql_sandbox = None
    if settings.postgres_dsn:
        sql_sandbox = settings.postgres_backend()
    elif settings.duckdb_path:
        from .duckdb_backend import DuckDBBackend

        sql_sandbox = DuckDBBackend(
            settings.duckdb_path,
            row_limit=settings.sql_row_limit,
            time_limit_s=settings.sql_time_limit_s,
        )
    try:
        from .config import bundled_receipt_public_key

        checks = verify_receipt(
            receipt,
            dataset,
            key=settings.receipt_key or bundled_receipt_public_key(),
            sql_sandbox=sql_sandbox,
            events=events,
            approved_definitions=settings.approved_definition_set() or None,
            reconciliation=settings.reconciliation_totals() or None,
            oracle=settings.load_oracle(),
            oracle_db=settings.load_oracle_db(),
            require_oracle=settings.require_oracle,
            require_signature=bool(settings.receipt_key),
            tolerance=settings.tolerance_policy(),
        )
    finally:
        if sql_sandbox is not None:
            sql_sandbox.close()
    if events is not None:
        # Optional: tie the receipt to the run log it came from, not just to the data.
        from .models import sha256_text
        from .store import substantive_events

        log = events.read(receipt.run_id)
        if not log:
            checks.append(Check(
                "events_hash", False,
                f"no events for run {receipt.run_id} in {events.path} - "
                "is this the database the run was created in?",
            ))
            return checks
        expected = sha256_text("".join(e.hash for e in substantive_events(log)))
        checks.append(
            Check(
                "events_hash",
                expected == receipt.events_hash,
                f"expected {receipt.events_hash[:16]}..., got {expected[:16]}...",
            )
        )
    return checks


def _verify_all(args: argparse.Namespace) -> int:
    from .snapshots import load_snapshot

    base = _verification_settings(args)
    if base is None:
        return 1
    if args.data_dir:
        base = replace(base, data_dir=args.data_dir)
    db_path = _effective_db(args, base)
    runs = RunStore(db_path)
    events = EventStore(db_path)
    total = verified = skipped = offset = 0
    results = []

    @lru_cache(maxsize=1)
    def resolve_dataset(sha: str) -> Dataset | None:
        snapshot = load_snapshot(base.workspace_data_dir, sha)
        if snapshot is not None:
            return snapshot
        if args.dataset:
            with suppress(OSError, ValueError):
                fallback = load_dataset(Path(args.dataset))
                if fallback.sha256() == sha:
                    return fallback
        return None

    while offset < args.limit:
        size = min(100, args.limit - offset)
        page = runs.list_runs(limit=size, offset=offset)
        for run in page:
            run_id = run["id"]
            receipt = runs.get_receipt(run_id)
            if receipt is None:
                skipped += 1
                continue
            total += 1
            sha = receipt.dataset_sha256
            dataset = resolve_dataset(sha)
            if receipt.run_id != run_id:
                checks = [Check("run_id", False, "receipt belongs to another run")]
            elif dataset is None:
                checks = [Check("dataset", False, f"dataset snapshot missing for {sha}")]
            else:
                checks = _verify_one(receipt, base, dataset, events)
            failure = next((c for c in checks if not c.ok), None)
            verified += failure is None
            if args.json:
                results.append({
                    "run_id": run_id,
                    "receipt_hash": receipt.receipt_hash,
                    "external_truth": receipt.effective_external_truth,
                    "ok": failure is None,
                    "checks": [asdict(c) for c in checks],
                })
            elif failure:
                print(f"FAIL {run_id} {failure.name}: {failure.detail}")
            else:
                print(f"PASS {run_id} {receipt.receipt_hash[:12]} {len(checks)} checks")
        offset += len(page)
        if len(page) < size:
            break
    if args.json:
        print(json.dumps({"ok": verified == total, "total": total, "verified": verified,
                          "skipped": skipped, "receipts": results}))
    else:
        if not total:
            print("no stored receipts")
        print(f"verified {verified}/{total} stored receipts "
              f"({skipped} runs without receipt skipped)")
    return 0 if verified == total else 1


def _verify_chain(args: argparse.Namespace) -> int:
    base = _verification_settings(args)
    if base is None:
        return 1
    db_path = _effective_db(args, base)
    events = EventStore(db_path)
    runs = RunStore(db_path)
    run_ids = [args.run_id] if args.run_id else [r["id"] for r in runs.list_runs(limit=args.limit)]
    if not run_ids:
        print("no runs")
        return 0
    broken = 0
    for run_id in run_ids:
        ok = events.verify_chain(run_id)
        print(f"CHAIN {'OK' if ok else 'BROKEN'} {run_id}")
        broken += 0 if ok else 1
    return 1 if broken else 0


def _compact(args: argparse.Namespace) -> int:
    from .store import compact_database

    base = _settings_with_flags(args)
    db_path = _effective_db(args, base)
    result = compact_database(db_path)
    print(
        f"compacted {db_path}: {result['before']:,} -> {result['after']:,} bytes "
        f"({result['reclaimed']:,} reclaimed)"
    )
    return 0


def _list_runs(args: argparse.Namespace) -> int:
    base = _verification_settings(args)
    if base is None:
        return 1
    db_path = _effective_db(args, base)
    runs = RunStore(db_path)
    records = runs.list_runs(limit=args.limit)
    if not records:
        print("no runs in", db_path)
        return 0
    print(f"{'run':<18} {'status':<11} {'dataset':<12} question")
    for record in records:
        print(
            f"{record['id']:<18} {record['status']:<11} {record['dataset']:<12} "
            f"{record['question'][:64]}"
        )
    return 0


def _report(args: argparse.Namespace) -> int:
    """Render the self-contained audit report for a stored receipt."""
    from .bundle import render_report_html, verification_command

    base = _verification_settings(args)
    if base is None:
        return 1
    db_path = _effective_db(args, base)
    runs = RunStore(db_path)
    receipt = runs.get_receipt(args.run_id)
    if receipt is None:
        print(f"no receipt for run {args.run_id}", file=sys.stderr)
        return 1
    document = render_report_html(receipt, verification_command(receipt))
    if args.out:
        Path(args.out).write_text(document, encoding="utf-8")
        print(f"wrote audit report for {args.run_id} to {args.out}")
    else:
        sys.stdout.write(document)
    return 0


def _show_run(args: argparse.Namespace) -> int:
    base = _verification_settings(args)
    if base is None:
        return 1
    db_path = _effective_db(args, base)
    events = EventStore(db_path)
    runs = RunStore(db_path)
    record = runs.get_run(args.run_id)
    if record is None:
        print(f"unknown run {args.run_id}", file=sys.stderr)
        return 1
    print(f"run      {record['id']}")
    print(f"question {record['question']}")
    print(f"dataset  {record['dataset']}")
    print(f"status   {record['status']}")
    print(f"created  {record['created_at']}")
    receipt = runs.get_receipt(args.run_id)
    if receipt:
        print(f"answer   {receipt.answer.display}  ({receipt.answer.confidence})")
        print(f"receipt  {receipt.receipt_hash}")
    print("\ntranscript")
    for event in events.read(args.run_id):
        if event.type == "run.status":
            print(f"  {event.seq:>2}  status            {event.payload['status']}")
        elif event.type == "claim.proposed":
            print(f"  {event.seq:>2}  analyst           {event.payload['claim']}")
        elif event.type == "challenge.issued":
            mark = "agrees" if event.payload["agrees"] else "DISAGREES"
            print(f"  {event.seq:>2}  verifier          {event.payload['value']:,.2f} ({mark})")
        elif event.type == "verdict.rendered":
            print(f"  {event.seq:>2}  verdict           {event.payload['kind']}")
        elif event.type == "adjudication.ruled":
            critique = event.payload["critique"][:80]
            print(f"  {event.seq:>2}  adjudicator       {event.payload['culprit']}: {critique}")
    return 0


def _prune(args: argparse.Namespace) -> int:
    base = _verification_settings(args)
    if base is None:
        return 1
    db_path = _effective_db(args, base)
    events, runs = EventStore(db_path), RunStore(db_path)
    records = runs.list_runs(limit=args.limit)
    keep, drop = records[: args.keep], records[args.keep :]
    if args.dry_run:
        for record in drop:
            print(f"would delete {record['id']}  {record['question'][:60]}")
        print(f"{len(drop)} run(s) would be deleted, {len(keep)} kept")
        return 0
    for record in drop:
        runs.delete_run(record["id"])
        events.delete_run(record["id"])
    from .snapshots import prune_snapshots

    snapshots_removed = (
        0 if args.dry_run else prune_snapshots(base.workspace_data_dir, keep=10)
    )
    print(
        f"deleted {len(drop)} run(s), kept {len(keep)}; "
        f"{'would prune' if args.dry_run else 'pruned'} {snapshots_removed} old snapshot(s)"
    )
    return 0


def _export_training(args: argparse.Namespace) -> int:
    import json as _json
    import sys

    from .training import dispute_example

    base = _verification_settings(args)
    if base is None:
        return 1
    db_path = _effective_db(args, base)
    events = EventStore(db_path)
    runs = RunStore(db_path)
    written = 0
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            for record in runs.list_runs(limit=args.limit):
                run_events = events.read(record["id"])
                question_func = (
                    e.payload.get("question", "")
                    for e in run_events
                    if e.type == "run.created"
                )
                question = next(question_func, "")
                row = dispute_example(record["id"], question, run_events)
                if row is not None:
                    fh.write(_json.dumps(row, sort_keys=True) + "\n")
                    written += 1
    else:
        for record in runs.list_runs(limit=args.limit):
            run_events = events.read(record["id"])
            question = next(
                (e.payload.get("question", "") for e in run_events if e.type == "run.created"), ""
            )
            row = dispute_example(record["id"], question, run_events)
            if row is not None:
                _json.dump(row, sys.stdout, sort_keys=True)
                sys.stdout.write("\n")
                written += 1
    print(f"wrote {written} example(s)", file=sys.stderr)
    return 0


def _resume(args: argparse.Namespace) -> int:
    from .warehouse import Warehouse

    base = _settings_with_flags(args)
    settings = replace(base, dataset_path=args.dataset)
    db_path = _effective_db(args, settings)
    seed = Path(settings.dataset_path)
    warehouse = Warehouse(
        seed if seed.is_dir() else seed.parent, settings.workspace_data_dir / "datasets"
    )
    events, runs = EventStore(db_path), RunStore(db_path)
    try:
        outcome = Orchestrator(settings, events, runs, warehouse=warehouse).resume(args.run_id)
    except KeyError:
        print(f"unknown run {args.run_id}", file=sys.stderr)
        return 1
    if outcome.answer is not None:
        print(f"Resumed and verified: {outcome.answer.display}")
        return 0
    print(f"Resumed: status {outcome.status.value} (no answer published)")
    return 2


def _benchmark(args: argparse.Namespace) -> int:
    from .benchmark import main as benchmark_main

    settings = _settings_with_flags(args)
    saved_workspace = os.environ.get("CROSSCHECK_WORKSPACE")
    if settings.workspace:
        os.environ["CROSSCHECK_WORKSPACE"] = settings.workspace
    else:
        os.environ.pop("CROSSCHECK_WORKSPACE", None)
    try:
        return benchmark_main(
            [
                "--orders", str(args.orders),
                "--out", args.out,
                "--postgres-dsn", args.postgres_dsn,
                "--only", args.only,
                "--child", args.child,
                "--duckdb-path", args.duckdb_path,
            ]
        )
    finally:
        if saved_workspace is None:
            os.environ.pop("CROSSCHECK_WORKSPACE", None)
        else:
            os.environ["CROSSCHECK_WORKSPACE"] = saved_workspace


def _mcp(args: argparse.Namespace) -> int:
    from .mcp import serve

    return serve(_settings_with_flags(args))


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .api import create_app
    from .logging import configure

    configure("INFO", args.log_format)
    uvicorn.run(
        create_app(_settings_with_flags(args)),
        host=args.host,
        port=args.port,
        log_level="info",
        log_config=None,  # keep our handler instead of uvicorn replacing it
    )
    return 0


def _add_workspace_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--workspace",
        "-w",
        default=None,
        help=(
            "workspace namespace for SQLite and state files (overrides "
            "CROSSCHECK_WORKSPACE; pass -w \"\" to reset to the default layout)"
        ),
    )


def _add_backend_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--postgres-dsn", default="", help="live PostgreSQL warehouse DSN")
    parser.add_argument("--duckdb", default="", help="DuckDB warehouse file (auto by default)")
    parser.add_argument("--sqlite", action="store_true", help="force the SQLite path")
    parser.add_argument("--oracle-pg-dsn", default="", help="separate PostgreSQL oracle DSN")
    parser.add_argument(
        "--require-oracle", action="store_true", help="fail closed without an oracle"
    )


def _settings_with_flags(args: argparse.Namespace) -> Settings:
    if getattr(args, "sqlite", False):
        os.environ["CROSSCHECK_AUTO_DUCKDB"] = "0"
    # An explicit CLI --workspace (including empty to reset the default) must be
    # applied before Settings validates CROSSCHECK_WORKSPACE, so a bad env value
    # cannot block a valid flag override.
    workspace_override = getattr(args, "workspace", None)
    saved_workspace: str | None = None
    popped_workspace = False
    if workspace_override is not None and "CROSSCHECK_WORKSPACE" in os.environ:
        saved_workspace = os.environ.pop("CROSSCHECK_WORKSPACE")
        popped_workspace = True
    try:
        settings = Settings()
    finally:
        if popped_workspace and saved_workspace is not None:
            os.environ["CROSSCHECK_WORKSPACE"] = saved_workspace
    if getattr(args, "postgres_dsn", ""):
        settings = replace(settings, postgres_dsn=args.postgres_dsn)
    if getattr(args, "duckdb", ""):
        settings = replace(settings, duckdb_path=args.duckdb)
    if getattr(args, "sqlite", False):
        settings = replace(settings, duckdb_path="", postgres_dsn="")
    if getattr(args, "oracle_pg_dsn", ""):
        settings = replace(settings, oracle_pg_dsn=args.oracle_pg_dsn)
    if getattr(args, "require_oracle", False):
        settings = replace(settings, require_oracle=True)
    if workspace_override is not None:
        settings = replace(settings, workspace=workspace_override)
    return settings


def _default_serve_port() -> int:
    """Platforms such as Railway, Fly.io and Heroku inject PORT; fall back to 8000."""
    raw = os.environ.get("PORT", "").strip()
    return int(raw) if raw.isdigit() else 8000


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="crosscheck", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the verification protocol on a question")
    run.add_argument("question")
    run.add_argument("--dataset")
    run.add_argument("--pace-ms", type=int, default=0)
    run.add_argument("--json", action="store_true", help="print the receipt as JSON")
    run.add_argument(
        "--db",
        default="",
        help="run/event SQLite database (default: CROSSCHECK_DB or crosscheck.db)",
    )
    _add_workspace_flag(run)
    _add_backend_flags(run)
    run.set_defaults(func=_run)

    verify = sub.add_parser("verify", help="re-execute a receipt and check it")
    verify.add_argument("receipt")
    verify.add_argument("--json", action="store_true", help="print verification results as JSON")
    verify.add_argument("--dataset")
    verify.add_argument(
        "--db", default="", help="also check the event digest against this run database"
    )
    _add_workspace_flag(verify)
    _add_backend_flags(verify)
    verify.set_defaults(func=_verify)

    audit = sub.add_parser("verify-all", help="re-verify stored receipts against their snapshots")
    audit.add_argument("--db", help="run database (default: CROSSCHECK_DB or crosscheck.db)")
    audit.add_argument("--data-dir", help="snapshot root (default: CROSSCHECK_DATA_DIR or var)")
    audit.add_argument("--dataset", help="fallback dataset if its hash matches a missing snapshot")
    audit.add_argument("--limit", type=int, default=1000, help="max recent runs (default: 1000)")
    audit.add_argument("--json", action="store_true", help="print verification results as JSON")
    _add_workspace_flag(audit)
    _add_backend_flags(audit)
    audit.set_defaults(func=_verify_all)

    export = sub.add_parser("export-training", help="export adjudicated disputes as JSONL")
    export.add_argument("--db", default="")
    export.add_argument("--out", default=None)
    export.add_argument("--limit", type=int, default=100)
    _add_workspace_flag(export)
    export.set_defaults(func=_export_training)

    resume = sub.add_parser("resume", help="continue a crashed run from its event log")
    resume.add_argument("run_id")
    resume.add_argument("--db", default="")
    resume.add_argument("--dataset", default="data/demo")
    _add_workspace_flag(resume)
    resume.set_defaults(func=_resume)

    chain = sub.add_parser("verify-chain", help="check the event log's hash chain")
    chain.add_argument("run_id", nargs="?", default="", help="one run (default: every stored run)")
    chain.add_argument("--db", default="")
    chain.add_argument("--limit", type=int, default=1000)
    _add_workspace_flag(chain)
    chain.set_defaults(func=_verify_chain)

    compact = sub.add_parser("compact", help="checkpoint the WAL and vacuum the database")
    compact.add_argument("--db", default="")
    _add_workspace_flag(compact)
    compact.set_defaults(func=_compact)

    listing = sub.add_parser("list", help="list stored runs")
    listing.add_argument("--db", default="")
    listing.add_argument("--limit", type=int, default=20)
    _add_workspace_flag(listing)
    listing.set_defaults(func=_list_runs)

    show = sub.add_parser("show", help="show one run and its transcript")
    show.add_argument("run_id")
    show.add_argument("--db", default="")
    _add_workspace_flag(show)
    show.set_defaults(func=_show_run)

    report = sub.add_parser("report", help="render a run's HTML audit report")
    report.add_argument("run_id")
    report.add_argument("--db", default="")
    report.add_argument("--out", default="", help="write HTML here (default: stdout)")
    _add_workspace_flag(report)
    report.set_defaults(func=_report)

    prune = sub.add_parser("prune", help="delete old runs (events, artifacts, receipts)")
    prune.add_argument("--db", default="")
    prune.add_argument("--keep", type=int, default=20, help="how many of the newest runs to keep")
    prune.add_argument("--limit", type=int, default=1000, help="how many runs to consider")
    prune.add_argument("--dry-run", action="store_true")
    _add_workspace_flag(prune)
    prune.set_defaults(func=_prune)

    bench = sub.add_parser("benchmark", help="measure SQLite vs DuckDB (and Postgres)")
    bench.add_argument("--orders", type=int, default=5_000)
    bench.add_argument("--out", default="", help="write the measured JSON report")
    bench.add_argument("--postgres-dsn", default="", help="include a live PostgreSQL run")
    bench.add_argument("--only", choices=["sqlite", "duckdb", "postgres"], default="")
    bench.add_argument("--child", choices=["sqlite", "duckdb", "postgres"], default="")
    bench.add_argument("--duckdb-path", default="")
    _add_workspace_flag(bench)
    bench.set_defaults(func=_benchmark)

    mcp = sub.add_parser("mcp", help="run the MCP server on stdio")
    _add_workspace_flag(mcp)
    mcp.set_defaults(func=_mcp)

    serve = sub.add_parser("serve", help="serve the web app and API")
    serve.add_argument("--port", type=int, default=_default_serve_port())
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument(
        "--log-format", choices=["text", "json"],
        default=os.environ.get("CROSSCHECK_LOG_FORMAT", "text"),
    )
    _add_workspace_flag(serve)
    serve.set_defaults(func=_serve)

    args = parser.parse_args(argv)
    try:
        result: int = args.func(args)
    except (ValueError, OSError, sqlite3.OperationalError) as exc:
        print(f"crosscheck: {exc}", file=sys.stderr)
        return 2
    return result


if __name__ == "__main__":
    raise SystemExit(main())
