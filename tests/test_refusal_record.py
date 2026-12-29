"""A refused run still leaves a signed, verifiable record of why nothing was published."""

from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from crosscheck import cli
from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.models import RefusalRecord
from crosscheck.refusals import verify_refusal
from crosscheck.warehouse import Warehouse

BAD_QUESTION = "What is the CEO's favorite color?"
GOOD_QUESTION = "What was net revenue in Q3 for enterprise customers?"


def _pem_pair() -> tuple[str, str]:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    private = Ed25519PrivateKey.generate()
    priv = private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    pub = private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return priv, pub


def _client(tmp_path: Path, receipt_key: str = "") -> TestClient:
    app = create_app(
        Settings(
            db_path=str(tmp_path / "runs.db"),
            data_dir=str(tmp_path / "var"),
            receipt_key=receipt_key,
        ),
        warehouse=Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    return TestClient(app)


def _wait(client: TestClient, question: str) -> dict:
    run_id = client.post(
        "/api/runs", json={"question": question, "dataset": "demo"}
    ).json()["run_id"]
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        detail = client.get(f"/api/runs/{run_id}").json()
        status = detail["run"]["status"]
        if status in {"COMPLETED", "FAILED"} or (status == "ESCALATED" and detail["escalation"]):
            return detail
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_refusal_record_is_served_for_escalated_runs_only(tmp_path):
    with _client(tmp_path) as client:
        escalated = _wait(client, BAD_QUESTION)
        assert escalated["run"]["status"] == "ESCALATED"
        run_id = escalated["run"]["id"]
        response = client.get(f"/api/runs/{run_id}/refusal")
        assert response.status_code == 200
        body = response.json()
        assert body["kind"] == "refusal"
        assert body["run_id"] == run_id
        assert body["reason"] == escalated["escalation"]["reason"]
        assert body["attempts"] == escalated["escalation"]["attempts"]
        assert len(body["dataset_sha256"]) == 64
        assert len(body["record_hash"]) == 64
        assert "answer" not in body and "value" not in body
        record = RefusalRecord.model_validate(body)
        assert all(check.ok for check in verify_refusal(record))

        completed = _wait(client, GOOD_QUESTION)
        assert completed["run"]["status"] == "COMPLETED"
        assert client.get(f"/api/runs/{completed['run']['id']}/refusal").status_code == 409
        assert client.get("/api/runs/run_does_not_exist/refusal").status_code == 404


def test_signed_refusal_verifies_and_tampering_fails_seal_and_signature(tmp_path):
    priv, pub = _pem_pair()
    _, other_pub = _pem_pair()
    with _client(tmp_path, receipt_key=priv) as client:
        escalated = _wait(client, BAD_QUESTION)
        run_id = escalated["run"]["id"]
        body = client.get(f"/api/runs/{run_id}/refusal").json()
    record = RefusalRecord.model_validate(body)
    assert record.signature_algorithm == "ed25519" and record.signature
    assert all(check.ok for check in verify_refusal(record, key=pub, require_signature=True))
    wrong_key = verify_refusal(record, key=other_pub, require_signature=True)
    assert any(check.name == "signature" and not check.ok for check in wrong_key)

    tampered = record.model_copy(update={"reason": "a friendlier reason"})
    assert not tampered.verify_seal()
    assert any(c.name == "seal" and not c.ok for c in verify_refusal(tampered, key=pub))
    resealed = tampered.sealed()
    assert resealed.verify_seal()
    checks = verify_refusal(resealed, key=pub, require_signature=True)
    assert not next(c for c in checks if c.name == "signature").ok


def test_cli_verifies_unsigned_and_signed_refusal_records(tmp_path, monkeypatch, capsys):
    with _client(tmp_path) as client:
        escalated = _wait(client, BAD_QUESTION)
        body = client.get(f"/api/runs/{escalated['run']['id']}/refusal").json()
    path = tmp_path / "refusal.json"
    path.write_text(json.dumps(body))
    assert cli.main(["verify", str(path), "--db", str(tmp_path / "runs.db")]) == 0
    output = capsys.readouterr().out
    assert "REFUSAL RECORD VERIFIED" in output
    assert "certifies no answer" in output
    assert "NOTE unsigned refusal" in output
    assert "[PASS] events_hash" in output

    tampered = dict(body, reason="rewritten")
    path.write_text(json.dumps(tampered))
    assert cli.main(["verify", str(path)]) == 1
    assert "REFUSAL RECORD INVALID" in capsys.readouterr().out

    priv, pub = _pem_pair()
    signed_dir = tmp_path / "signed"
    signed_dir.mkdir()
    with _client(signed_dir, receipt_key=priv) as client:
        escalated = _wait(client, BAD_QUESTION)
        signed_body = client.get(f"/api/runs/{escalated['run']['id']}/refusal").json()
    signed_path = tmp_path / "signed-refusal.json"
    signed_path.write_text(json.dumps(signed_body))
    monkeypatch.setattr(
        cli,
        "Settings",
        lambda: Settings(
            db_path=str(tmp_path / "runs.db"),
            data_dir=str(tmp_path / "var"),
            receipt_key=pub,
        ),
    )
    assert cli.main(["verify", str(signed_path)]) == 0
    output = capsys.readouterr().out
    assert "REFUSAL RECORD VERIFIED" in output
    assert "[PASS] signature" in output
    resealed = RefusalRecord.model_validate(dict(signed_body, reason="rewritten")).sealed()
    signed_path.write_text(json.dumps(resealed.model_dump(mode="json")))
    assert cli.main(["verify", str(signed_path)]) == 1
    assert "[FAIL] signature" in capsys.readouterr().out
