"""external_truth: accurate, sealed, tamper-evident and consistent across surfaces."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from crosscheck import cli
from crosscheck.api import create_app
from crosscheck.bundle import render_report_html, verification_command
from crosscheck.client import RunResult
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import Receipt
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tools.recompute import recompute_metric
from crosscheck.warehouse import Warehouse

QUESTION = "What was net revenue in Q3 for enterprise customers?"
FILTERS = {
    "segment": "enterprise",
    "start": "2026-07-01",
    "end": "2026-09-30",
}


def _oracle_receipt(tmp_path):
    base = demo_dataset()
    oracle_dir = tmp_path / "oracle"
    base.write_csvs(oracle_dir)
    settings = Settings(
        oracle_dataset=str(oracle_dir),
        data_dir=str(tmp_path / "var"),
    )
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(QUESTION, base, pace_ms=0)
    assert outcome.receipt is not None
    return base, events, runs, settings, outcome.receipt


def _control_receipt(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    base = demo_dataset()
    certified = recompute_metric(base, metric="revenue", **FILTERS)["value"]
    path = tmp_path / "gl-totals.json"
    path.write_text(
        json.dumps(
            {
                base.sha256(): [
                    {
                        "metric": "revenue",
                        "filters": FILTERS,
                        "expected": certified,
                        "label": "operator GL extract",
                    }
                ]
            }
        )
    )
    settings = Settings(
        reconciliation_path=str(path),
        data_dir=str(tmp_path / "var"),
    )
    events, runs = EventStore(), RunStore()
    outcome = Orchestrator(settings, events, runs).start(QUESTION, base, pace_ms=0)
    assert outcome.receipt is not None
    return base, events, runs, settings, outcome.receipt


def _failed_names(checks):
    return {check.name for check in checks if not check.ok}


def test_same_snapshot_new_receipt_is_explicit_false_and_verifies():
    base = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, base, pace_ms=0
    )
    receipt = outcome.receipt
    assert receipt is not None
    assert receipt.external_truth is False
    assert receipt.effective_external_truth is False
    assert "external_truth" in receipt.model_dump()
    checks = verify_receipt(receipt, base)
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    check = next(c for c in checks if c.name == "external_truth.consistent")
    assert check.ok
    report = render_report_html(receipt, verification_command(receipt))
    assert "External truth" in report and "same-snapshot only" in report


def test_oracle_receipt_is_true_and_all_surfaces_agree(tmp_path):
    base, events, runs, settings, receipt = _oracle_receipt(tmp_path)
    assert receipt.external_truth is True
    assert receipt.effective_external_truth is True
    checks = verify_receipt(receipt, base, oracle=base)
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    assert next(c for c in checks if c.name == "external_truth.consistent").ok

    issued = next(e for e in events.read(receipt.run_id) if e.type == "receipt.issued")
    assert issued.payload["external_truth"] is True

    warehouse = Warehouse(Path("data/demo"), tmp_path / "warehouse")
    app = create_app(settings, events, runs, warehouse)
    with TestClient(app) as client:
        detail = client.get(f"/api/runs/{receipt.run_id}").json()
        assert detail["external_truth"] is True
        assert detail["assurance"] == "independent-source"
        verified = client.post(f"/api/runs/{receipt.run_id}/verify").json()
        assert verified["ok"] is True
        assert verified["external_truth"] is True
        portable = client.post("/api/verify", json=receipt.model_dump()).json()
        assert portable["ok"] is True
        assert portable["receipts"][0]["external_truth"] is True
        report = client.get(f"/api/runs/{receipt.run_id}/report").text
        assert "External truth" in report
        assert "present (independent oracle or operator control total)" in report
        bundle = client.get(f"/api/runs/{receipt.run_id}/bundle").content
    app.state.manager.shutdown()
    with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
        report = archive.read("report.html").decode()
        assert "present (independent oracle or operator control total)" in report
        assert "External truth" in report
    observed = RunResult.from_api(
        {"run": {"id": receipt.run_id, "status": "COMPLETED"}, "external_truth": True}
    )
    assert observed.external_truth is True


def test_control_total_receipt_is_true_and_report_agrees(tmp_path, monkeypatch, capsys):
    base, events, runs, settings, receipt = _control_receipt(tmp_path)
    assert receipt.external_truth is True
    assert receipt.effective_external_truth is True
    assert receipt.reconciliation_expected == receipt.answer.value
    checks = verify_receipt(receipt, base)
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    assert next(c for c in checks if c.name == "external_truth.consistent").ok
    issued = next(e for e in events.read(receipt.run_id) if e.type == "receipt.issued")
    assert issued.payload["external_truth"] is True
    report = render_report_html(receipt, verification_command(receipt))
    assert "present (independent oracle or operator control total)" in report
    assert "Control total" in report

    # CLI presentation prints the applied control total as external truth.
    _print_assurance = cli._print_assurance
    _print_assurance(receipt)
    assert "external_truth: True" in capsys.readouterr().out
    _print_assurance(None)
    output = capsys.readouterr().out
    assert "external_truth: False" in output and "None" not in output

    # Full CLI run path with the same control total.
    db = tmp_path / "cli.db"
    cli_settings = Settings(
        db_path=str(db),
        data_dir=str(tmp_path / "cli-var"),
        reconciliation_path=settings.reconciliation_path,
    )
    monkeypatch.setattr(cli, "Settings", lambda: cli_settings)
    assert cli.main(["run", QUESTION]) == 0
    assert "external_truth: True" in capsys.readouterr().out


def test_tampering_false_to_true_fails_seal_and_resealed_verification():
    base = demo_dataset()
    receipt = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, base, pace_ms=0
    ).receipt
    assert receipt is not None
    forged = receipt.model_copy(update={"external_truth": True})
    assert forged.verify_seal() is False
    assert _failed_names(verify_receipt(forged, base)) >= {"seal", "external_truth.consistent"}

    resealed = forged.sealed()
    assert resealed.verify_seal() is True
    checks = verify_receipt(resealed, base)
    assert "external_truth.consistent" in _failed_names(checks)
    assert resealed.effective_external_truth is False


def test_tampering_true_to_false_on_oracle_receipt_fails(tmp_path):
    base, _, _, _, receipt = _oracle_receipt(tmp_path)
    forged = receipt.model_copy(update={"external_truth": False})
    assert forged.verify_seal() is False
    resealed = forged.sealed()
    assert resealed.verify_seal() is True
    checks = verify_receipt(resealed, base, oracle=base)
    assert "external_truth.consistent" in _failed_names(checks)
    assert resealed.effective_external_truth is True


def test_legacy_receipt_without_field_verifies_and_derives_truth(tmp_path, capsys):
    base, _, _, _, oracle_receipt = _oracle_receipt(tmp_path)
    legacy_data = oracle_receipt.model_dump(mode="json")
    legacy_data.pop("external_truth")
    legacy = Receipt.model_validate(legacy_data).sealed()
    assert legacy.external_truth is None
    assert legacy.effective_external_truth is True
    checks = verify_receipt(legacy, base, oracle=base)
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    external = next(c for c in checks if c.name == "external_truth.consistent")
    assert external.ok and "legacy receipt omits external_truth" in external.detail
    report = render_report_html(legacy, verification_command(legacy))
    assert "present (independent oracle or operator control total)" in report
    cli._print_assurance(legacy)
    assert "external_truth: True" in capsys.readouterr().out
    assert cli._verification_json(legacy, checks, True)["external_truth"] is True

    # A control-total legacy receipt also derives true.
    base_c, _, _, _, control_receipt = _control_receipt(tmp_path / "control")
    legacy_control_data = control_receipt.model_dump(mode="json")
    legacy_control_data.pop("external_truth")
    legacy_control = Receipt.model_validate(legacy_control_data).sealed()
    assert legacy_control.external_truth is None
    assert legacy_control.effective_external_truth is True
    control_checks = verify_receipt(legacy_control, base_c)
    assert all(check.ok for check in control_checks), [
        c.line() for c in control_checks if not c.ok
    ]
    assert cli._verification_json(legacy_control, control_checks, True)["external_truth"] is True


def test_legacy_same_snapshot_receipt_derives_false_and_verifies():
    base = demo_dataset()
    receipt = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, base, pace_ms=0
    ).receipt
    assert receipt is not None
    legacy_data = receipt.model_dump(mode="json")
    legacy_data.pop("external_truth")
    legacy = Receipt.model_validate(legacy_data).sealed()
    assert legacy.external_truth is None
    assert legacy.effective_external_truth is False
    checks = verify_receipt(legacy, base)
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    assert "same-snapshot only" in render_report_html(
        legacy, verification_command(legacy)
    )


def test_api_resealed_external_truth_forgery_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSSCHECK_AUTO_DUCKDB", "0")
    base = demo_dataset()
    receipt = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, base, pace_ms=0
    ).receipt
    assert receipt is not None
    forged = receipt.model_copy(update={"external_truth": True}).model_dump(mode="json")
    app = create_app(
        Settings(data_dir=str(tmp_path / "api-var")),
        EventStore(),
        RunStore(),
        Warehouse(Path("data/demo"), tmp_path / "api-data"),
    )
    with TestClient(app) as client:
        sealed = client.post("/api/receipts/seal", json={"receipt": forged}).json()["receipt"]
        result = client.post("/api/verify", json=sealed).json()
    app.state.manager.shutdown()
    assert result["ok"] is False
    assert result["receipts"][0]["external_truth"] is False
    failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
    assert "external_truth.consistent" in failed


def test_console_uses_issued_external_truth_and_avoids_overclaiming():
    js = (Path(__file__).resolve().parent.parent / "web/assets/console.js").read_text()
    assert "ev.payload.external_truth" in js
    assert "independent oracle confirmed" not in js
    assert "external truth confirmed" in js
    assert "same-snapshot · no external truth" in js
