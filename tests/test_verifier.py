"""The receipt verifier + tamper lab: stateless replay, forgery detection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import Receipt
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "web" / "assets" / "sample-receipt.json"
PUBLIC_KEY = (ROOT / "config" / "receipt-public-key.pem").read_text()


def _sample() -> dict:
    return json.loads(SAMPLE.read_text())


def test_sample_receipt_verifies_statelessly():
    receipt = Receipt.model_validate(_sample())
    checks = verify_receipt(receipt, demo_dataset(), key=PUBLIC_KEY)
    assert checks and all(check.ok for check in checks)
    names = {check.name for check in checks}
    assert "signature" in names  # the hosted sample receipt is Ed25519-signed


@pytest.fixture(scope="module")
def client():
    warehouse = Warehouse(Path("data/demo"), Path("/tmp/crosscheck-verifier-datasets"))
    app = create_app(
        Settings(allow_local_datasets=True), EventStore(), RunStore(), warehouse
    )
    with TestClient(app) as test_client:
        yield test_client
    app.state.manager.shutdown()


def test_verifier_page_and_tamper_lab_assets(client):
    page = client.get("/verify")
    assert page.status_code == 200
    assert "Try to forge a receipt." in page.text
    assert "/assets/verifier.js" in page.text
    assert "Re-seal after tampering" in page.text
    script = client.get("/assets/verifier.js")
    assert script.status_code == 200
    for needle in ("/api/verify", "/api/receipts/seal", "data-tamper", "sample-receipt.json"):
        assert needle in script.text
    # nav entry is visible on the main pages
    for path in ("/", "/console", "/runs"):
        assert 'href="/verify"' in client.get(path).text


def test_verify_endpoint_accepts_the_sample_and_rejects_a_tampered_twin(client):
    sample = _sample()
    original = client.post("/api/verify", json=sample)
    assert original.status_code == 200
    assert original.json()["ok"] is True

    forged = json.loads(json.dumps(sample))
    forged["answer"]["value"] += 1
    checked = client.post("/api/verify", json=forged).json()
    assert checked["ok"] is False
    failed = {c["name"] for c in checked["receipts"][0]["checks"] if not c["ok"]}
    assert "seal" in failed and "answer" in failed


def test_resealing_a_forged_receipt_still_fails_reexecution(client):
    sample = _sample()
    forged = json.loads(json.dumps(sample))
    forged["answer"]["value"] += 1
    sealed = client.post("/api/receipts/seal", json={"receipt": forged})
    assert sealed.status_code == 200
    resealed = sealed.json()["receipt"]
    assert resealed["receipt_hash"] != sample["receipt_hash"]

    checked = client.post("/api/verify", json=resealed).json()
    assert checked["ok"] is False
    failed = {c["name"] for c in checked["receipts"][0]["checks"] if not c["ok"]}
    assert "seal" not in failed
    assert "answer" in failed


def test_tampering_a_step_or_the_question_is_caught_even_after_reseal(client):
    for mutate in (
        lambda r: r["steps"][0].__setitem__("value", r["steps"][0]["value"] + 1),
        lambda r: r.__setitem__(
            "question", r["question"].replace("enterprise", "midmarket")
        ),
    ):
        forged = json.loads(json.dumps(_sample()))
        mutate(forged)
        resealed = client.post("/api/receipts/seal", json=forged).json()["receipt"]
        result = client.post("/api/verify", json=resealed).json()
        assert result["ok"] is False
        failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
        assert failed


def test_stripping_the_rejected_attempt_from_a_two_attempt_receipt_fails(client):
    """Attempts > 1 must carry the rejected evidence and rulings that justify them."""
    forged = json.loads(json.dumps(_sample()))
    forged["rejected_steps"] = []
    forged["rulings"] = []
    resealed = client.post("/api/receipts/seal", json=forged).json()["receipt"]
    result = client.post("/api/verify", json=resealed).json()
    assert result["ok"] is False
    failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
    assert "attempts" in failed
    assert result["receipts"][0]["provenance_checked"] is False


def test_first_pass_receipt_cannot_carry_rejected_steps(client):
    forged = json.loads(json.dumps(_sample()))
    forged["answer"]["attempts"] = 1
    resealed = client.post("/api/receipts/seal", json=forged).json()["receipt"]
    result = client.post("/api/verify", json=resealed).json()
    assert result["ok"] is False
    failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
    assert "attempts" in failed


def test_inconsistent_provenance_fields_fail_even_after_reseal(client):
    mutations = (
        lambda r: r.__setitem__("assurance", "externally-reconciled"),
        lambda r: r.__setitem__("assurance", "independent-source"),  # no oracle bound
        lambda r: r.__setitem__("model_mode", "quantum-oracle"),
    )
    for mutate in mutations:
        forged = json.loads(json.dumps(_sample()))
        mutate(forged)
        resealed = client.post("/api/receipts/seal", json=forged).json()["receipt"]
        result = client.post("/api/verify", json=resealed).json()
        assert result["ok"] is False
        failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
        assert "provenance.fields" in failed


def test_rewriting_attempts_and_stripping_correction_fails_the_signature(client):
    """Round-125 bypass: set attempts=1, strip rejected steps/rulings, re-seal."""
    forged = json.loads(json.dumps(_sample()))
    forged["answer"]["attempts"] = 1
    forged["rejected_steps"] = []
    forged["rulings"] = []
    resealed = client.post("/api/receipts/seal", json=forged).json()["receipt"]
    result = client.post("/api/verify", json=resealed).json()
    assert result["ok"] is False
    failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
    assert "signature" in failed


def test_faking_model_mode_or_events_hash_on_a_signed_receipt_fails(client):
    for mutate in (
        lambda r: r.__setitem__("model_mode", "online"),
        lambda r: r.__setitem__("events_hash", "0" * 64),
        lambda r: r.__setitem__("run_id", "run_forged0000"),
    ):
        forged = json.loads(json.dumps(_sample()))
        mutate(forged)
        resealed = client.post("/api/receipts/seal", json=forged).json()["receipt"]
        result = client.post("/api/verify", json=resealed).json()
        assert result["ok"] is False
        failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
        assert "signature" in failed


def test_hosted_verifier_requires_a_signature_when_signing_key_is_set(tmp_path):
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.config import Settings
    from crosscheck.warehouse import Warehouse

    key = (Path("/data/home/.local/share/crosscheck-local/receipt_signing_key.pem"))
    if not key.exists():
        pytest.skip("hosted signing key not present in this environment")
    app = create_app(
        Settings(receipt_key=key.read_text()),
        EventStore(),
        RunStore(),
        Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    with TestClient(app) as client:
        signed = client.post("/api/verify", json=_sample()).json()
        assert signed["ok"] is True
        unsigned = json.loads(json.dumps(_sample()))
        unsigned["signature"] = ""
        unsigned["signature_algorithm"] = ""
        # Keep the body hash valid for an unsigned twin: recompute the seal first.
        sealed = client.post("/api/receipts/seal", json=unsigned).json()["receipt"]
        result = client.post("/api/verify", json=sealed).json()
        assert result["ok"] is False
        failed = {c["name"] for c in result["receipts"][0]["checks"] if not c["ok"]}
        assert "signature" in failed
    app.state.manager.shutdown()


def test_public_key_cannot_be_used_as_an_hmac_secret_to_forge_a_receipt():
    """The receipt must not choose a weaker algorithm than the trusted key supports."""
    import hashlib
    import hmac

    forged = json.loads(json.dumps(_sample()))
    forged["model_mode"] = "online"
    forged["run_id"] = "run_forged0000"
    forged["events_hash"] = "0" * 64
    sealed = Receipt.model_validate(forged).sealed()
    digest = hmac.new(
        PUBLIC_KEY.encode(), sealed.receipt_hash.encode(), hashlib.sha256
    ).hexdigest()
    downgraded = sealed.model_copy(
        update={"signature_algorithm": "hmac-sha256", "signature": digest}
    )
    checks = verify_receipt(downgraded, demo_dataset(), key=PUBLIC_KEY)
    signature = next(check for check in checks if check.name == "signature")
    assert signature.ok is False
    with pytest.raises(ValueError, match="private key"):
        Receipt.model_validate(_sample()).signed(PUBLIC_KEY)


def test_stripping_definition_or_signature_fails_strict_verification():
    receipt = Receipt.model_validate(_sample())
    forged = receipt.model_copy(deep=True)
    forged.definition = ""
    forged.signature = ""
    forged.signature_algorithm = ""
    sealed = forged.sealed()
    checks = verify_receipt(
        sealed,
        demo_dataset(),
        key=PUBLIC_KEY,
        approved_definitions={"revenue:booked-all-statuses-v1"},
        require_signature=True,
    )
    failed = {check.name for check in checks if not check.ok}
    assert {"definition.bound", "definition.approved", "signature"} <= failed


def test_bundled_key_verifies_signed_receipt_from_any_working_directory(
    tmp_path, monkeypatch, capsys
):
    from crosscheck import cli
    from crosscheck.config import bundled_receipt_public_key

    monkeypatch.chdir(tmp_path)
    assert bundled_receipt_public_key().strip() == PUBLIC_KEY.strip()
    receipt = Receipt.model_validate(_sample())
    checks = verify_receipt(
        receipt, demo_dataset(), key=bundled_receipt_public_key()
    )
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    # The CLI uses the bundled key (not a cwd-relative config file).
    assert (
        cli.main(["verify", str(SAMPLE), "--dataset", str(ROOT / "data" / "demo")]) == 0
    )
    assert "RECEIPT VERIFIED" in capsys.readouterr().out
