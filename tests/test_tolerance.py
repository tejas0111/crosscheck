"""Numeric agreement policy: absolute + relative tolerance, sealed and re-checked."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from crosscheck.agents.adjudicator import Adjudicator
from crosscheck.agents.verifier import Verifier
from crosscheck.budget import Budget
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.models import Challenge, Proposal, Receipt, RunStatus, SubQuestion
from crosscheck.orchestrator import Orchestrator
from crosscheck.protocol import ProtocolViolation, RunFacts, transition
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore
from crosscheck.tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from crosscheck.tools.registry import Toolbox
from crosscheck.tools.sql import SQLSandbox

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "web" / "assets" / "sample-receipt.json"
PUBLIC_KEY = (ROOT / "config" / "receipt-public-key.pem").read_text()
QUESTION = "What was net revenue in Q3 for enterprise customers?"


def test_absolute_tolerance_boundaries_and_float_slack():
    policy = TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=0)
    # 100.01 - 100.0 is 0.010000000000005 in binary floats; one cent still agrees.
    assert abs(100.01 - 100.0) > 0.01
    assert policy.within(100.0, 100.01)
    assert policy.within(100.0, 100.010001) is False
    assert policy.within(100.0, 100.02) is False


def test_relative_tolerance_boundaries_use_larger_magnitude():
    policy = TolerancePolicy(abs_tolerance=0.0, rel_tolerance_bps=50)  # 0.5%
    assert policy.within(1_000.0, 1_005.0) is True
    assert policy.within(1_000.0, 1_005.031) is False
    assert policy.within(1_000.0, 995.0) is True
    assert policy.within(1_000.0, 994.96) is False
    # Symmetry and the larger of |a| and |b| as the relative base.
    assert policy.within(1_005.0, 1_000.0) is True
    assert policy.within(-1_000.0, -1_005.0) is True
    assert policy.within(-1_000.0, -1_006.0) is False


def test_absolute_and_relative_combine_as_the_looser_floor():
    policy = TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=50)  # 0.5%
    # Low magnitude: absolute floor (0.01) beats relative (0.005).
    assert policy.within(1.0, 1.01)
    assert policy.within(1.0, 1.0201) is False
    # High magnitude: relative allowance (5.0) beats absolute (0.01).
    assert policy.within(1_000.0, 1_005.0)
    assert policy.within(1_000.0, 1_006.0) is False


def test_zero_and_negative_values():
    policy = TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=100)
    # Relative tolerance cannot widen agreement around zero: only the absolute floor.
    assert policy.within(0.0, 0.01)
    assert policy.within(0.0, 0.02) is False
    assert policy.within(0.0, -0.01)
    assert policy.within(-0.0, 0.0)
    relative_only = TolerancePolicy(abs_tolerance=0.0, rel_tolerance_bps=100)
    assert relative_only.within(0.0, 1e-6) is False
    absolute_only = TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=0)
    assert absolute_only.within(-100.0, -100.01)
    assert absolute_only.within(-100.0, -100.02) is False
    # With a relative floor the negative value uses the same 1% allowance.
    assert policy.within(-100.0, -100.9)
    assert policy.within(-100.0, -102.0) is False
    # Large negative values use the same relative allowance.
    relative = TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=50)
    assert relative.within(-10_000.0, -10_050.0)
    assert relative.within(-10_000.0, -10_051.0) is False


def test_non_finite_values_never_agree_and_invalid_policies_reject():
    policy = TolerancePolicy()
    assert policy.within(float("nan"), 0.0) is False
    assert policy.within(float("inf"), float("inf")) is False
    for kwargs in (
        {"abs_tolerance": -0.01},
        {"rel_tolerance_bps": -1},
        {"abs_tolerance": float("nan")},
        {"rel_tolerance_bps": float("inf")},
    ):
        with pytest.raises(ValueError):
            TolerancePolicy(**kwargs)
    with pytest.raises(ValueError):
        TolerancePolicy.from_dict({"abs_tolerance": 0.01, "rel_tolerance_bps": -2})
    with pytest.raises(ValueError):
        TolerancePolicy.from_dict({"unknown": 1})


def test_policy_serialization_roundtrip():
    policy = TolerancePolicy(abs_tolerance=0.02, rel_tolerance_bps=25)
    assert policy.to_dict() == {"abs_tolerance": 0.02, "rel_tolerance_bps": 25.0}
    assert TolerancePolicy.from_dict(policy.to_dict()) == policy
    assert TolerancePolicy.from_dict({}) == DEFAULT_TOLERANCE
    assert TolerancePolicy.from_dict(None) == DEFAULT_TOLERANCE


def test_settings_validate_tolerances_and_expose_policy():
    settings = Settings(abs_tolerance=0.02, rel_tolerance_bps=25)
    assert settings.tolerance_policy() == TolerancePolicy(0.02, 25)
    with pytest.raises(ValueError):
        Settings(abs_tolerance=-1)
    with pytest.raises(ValueError):
        Settings(rel_tolerance_bps=-1)


def test_protocol_transition_uses_facts_tolerance_policy():
    facts = RunFacts(
        proposal_value=100.0,
        challenge_value=100.5,
        proposal_method="sql",
        challenge_method="recompute",
        proposal_artifact="art_a",
        challenge_artifact="art_b",
    )
    with pytest.raises(ProtocolViolation, match="disagree"):
        transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, facts)
    facts.tolerance = TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=100)  # 1.0
    assert transition(RunStatus.CHALLENGING, RunStatus.ACCEPTED, facts) is RunStatus.ACCEPTED


def test_verifier_uses_configured_relative_tolerance():
    dataset = demo_dataset()
    filters = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    proposal = Proposal(
        claim="close",
        value=97654.58,  # $1 above the true $97,653.58
        sql="SELECT 1",
    )
    sub = SubQuestion(
        id="sq-1", question="What was net revenue?", metric="revenue", filters=filters
    )
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    default = Verifier(None, Budget(), toolbox).challenge(sub, proposal)
    assert default.challenge.agrees is False
    tolerant = Verifier(
        None,
        Budget(),
        toolbox,
        tolerance=TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=1),  # ~9.77 here
    ).challenge(sub, proposal)
    assert tolerant.challenge.agrees is True
    assert "relative" in tolerant.challenge.reasoning


def test_adjudicator_uses_configured_relative_tolerance():
    from crosscheck.tools.sql import SQLResult

    dataset = demo_dataset()
    toolbox = Toolbox(dataset, SQLSandbox(dataset), Budget())
    proposal = Proposal(claim="near", value=1_000.5, sql="SELECT 1")
    challenge = Challenge(agrees=False, value=1_000.0, detail={})
    sub = SubQuestion(id="sq-1", question="What was revenue?", metric="revenue")
    sql_result = SQLResult(sql="SELECT 1", columns=["n"], rows=[[1]])
    default = Adjudicator(None, Budget(), toolbox)
    default._own_numbers = lambda _sub: (1_000.0, 1_000.0)  # type: ignore[method-assign]
    strict_ruling = default._rule(proposal, challenge, sub)
    assert strict_ruling.culprit == "analyst" and strict_ruling.actionable
    tolerant = Adjudicator(
        None,
        Budget(),
        toolbox,
        tolerance=TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=100),  # 1%
    )
    tolerant._own_numbers = lambda _sub: (1_000.0, 1_000.0)  # type: ignore[method-assign]
    ruling = tolerant._rule(proposal, challenge, sub)
    assert ruling.culprit == "none" and ruling.actionable is False
    # reconcile/receipt paths share the same policy object.
    assert tolerant.adjudicate(sub, proposal, sql_result, challenge).culprit == "none"


def test_new_receipt_seals_tolerance_and_old_sample_still_verifies(tmp_path):
    # Legacy sample has no tolerance field and keeps its original seal.
    sample = Receipt.model_validate(json.loads(SAMPLE.read_text()))
    assert sample.tolerance == {}
    sample_checks = verify_receipt(sample, demo_dataset(), key=PUBLIC_KEY)
    assert all(check.ok for check in sample_checks)
    assert "tolerance.policy" not in {check.name for check in sample_checks}

    dataset = demo_dataset()
    settings = Settings(
        abs_tolerance=0.01,
        rel_tolerance_bps=5,
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "var"),
    )
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    outcome = Orchestrator(settings, events, runs).start(QUESTION, dataset, pace_ms=0)
    assert outcome.status is RunStatus.COMPLETED and outcome.receipt is not None
    receipt = outcome.receipt
    assert receipt.tolerance == {"abs_tolerance": 0.01, "rel_tolerance_bps": 5.0}
    assert outcome.receipt.verify_seal()
    record = runs.get_run(outcome.run_id)
    assert record is not None
    assert record["config"]["tolerance"] == receipt.tolerance
    run_created = next(e for e in events.read(outcome.run_id) if e.type == "run.created")
    assert run_created.payload["tolerance"] == receipt.tolerance

    checks = verify_receipt(receipt, dataset, events=events)
    assert all(check.ok for check in checks), [c.line() for c in checks if not c.ok]
    assert any(c.name == "tolerance.policy" and c.ok for c in checks)
    assert any(c.name == "tolerance.provenance" and c.ok for c in checks)
    # Event provenance authenticates the sealed custom policy even without an
    # explicit verifier policy argument.
    provenance_only = verify_receipt(receipt, dataset, events=events)
    assert all(check.ok for check in provenance_only), [
        c.line() for c in provenance_only if not c.ok
    ]

    # A verifier configured with a different policy refuses to verify under it.
    mismatched = verify_receipt(receipt, dataset, tolerance=TolerancePolicy())
    failed = {c.name for c in mismatched if not c.ok}
    assert "tolerance.policy" in failed

    # A forged receipt cannot widen tolerance when verification supplies its own.
    forged = receipt.model_copy(
        update={"tolerance": {"abs_tolerance": 1_000_000.0, "rel_tolerance_bps": 0.0}}
    ).sealed()
    forged_checks = verify_receipt(forged, dataset, tolerance=DEFAULT_TOLERANCE)
    assert not next(c for c in forged_checks if c.name == "tolerance.policy").ok

    # The event log also pins the sealed policy to the run's recorded config.
    forged_provenance = receipt.model_copy(
        update={"tolerance": {"abs_tolerance": 0.01, "rel_tolerance_bps": 100.0}}
    ).sealed()
    provenance_checks = verify_receipt(forged_provenance, dataset, events=events)
    assert not next(c for c in provenance_checks if c.name == "tolerance.provenance").ok


def test_invalid_sealed_tolerance_fails_closed(tmp_path):
    dataset = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, dataset, pace_ms=0
    )
    assert outcome.receipt is not None
    bad = outcome.receipt.model_copy(
        update={"tolerance": {"abs_tolerance": -1.0, "rel_tolerance_bps": 0.0}}
    ).sealed()
    checks = verify_receipt(bad, dataset)
    policy = next(c for c in checks if c.name == "tolerance.policy")
    assert policy.ok is False
    assert "invalid" in policy.detail.lower()


def test_receipt_verification_uses_sealed_relative_tolerance_on_steps(tmp_path):
    dataset = demo_dataset()
    settings = Settings(
        abs_tolerance=0.01,
        rel_tolerance_bps=10,  # 0.1%; ~$97.65 at this answer
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "var"),
    )
    outcome = Orchestrator(
        settings, EventStore(settings.db_path), RunStore(settings.db_path)
    ).start(QUESTION, dataset, pace_ms=0)
    assert outcome.receipt is not None
    # Nudge the recompute step by $0.10: outside 0.01 absolute, inside 10 bps.
    receipt = outcome.receipt.model_copy(deep=True)
    receipt.steps[1].value += 0.10
    receipt = receipt.sealed()
    checks = verify_receipt(receipt, dataset, tolerance=settings.tolerance_policy())
    failed = [c.line() for c in checks if not c.ok]
    assert not failed, failed
    assert next(c for c in checks if c.name == "accepted[1].recompute.value").ok
    # Under the legacy absolute-only policy that same step must fail.
    strict = verify_receipt(receipt, dataset, tolerance=DEFAULT_TOLERANCE)
    strict_failed = {c.name for c in strict if not c.ok}
    assert "accepted[1].recompute.value" in strict_failed
    # Without an explicit policy there is no authentication: an unsigned receipt
    # does not get to self-authorize the custom tolerance.
    self_declared = verify_receipt(receipt, dataset)
    self_failed = {c.name for c in self_declared if not c.ok}
    assert "tolerance.policy" in self_failed
    assert "accepted[1].recompute.value" in self_failed


def test_unsigned_resealed_receipt_cannot_self_authorize_widened_tolerance(tmp_path):
    dataset = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, dataset, pace_ms=0
    )
    assert outcome.receipt is not None
    forged = outcome.receipt.model_copy(deep=True)
    forged.answer.value += 4_000.0
    forged.tolerance = {"abs_tolerance": 0.01, "rel_tolerance_bps": 500.0}
    forged = forged.sealed()
    checks = verify_receipt(forged, dataset)
    failed = {check.name for check in checks if not check.ok}
    assert "tolerance.policy" in failed
    assert "answer" in failed
    policy = next(check for check in checks if check.name == "tolerance.policy")
    assert policy.ok is False and "not authenticated" in policy.detail


def test_legacy_missing_or_non_dict_provenance_fails_closed(tmp_path):
    dataset = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, dataset, pace_ms=0
    )
    assert outcome.receipt is not None
    custom_policy = TolerancePolicy(abs_tolerance=0.01, rel_tolerance_bps=500)
    custom = outcome.receipt.model_copy(
        update={"tolerance": custom_policy.to_dict()}
    ).sealed()

    # Legacy run.created without tolerance accepts only default-policy receipts.
    legacy_events = EventStore()
    legacy_events.append(
        custom.run_id,
        "run.created",
        "system",
        {"model": "offline-policy", "question": QUESTION},
    )
    checks = verify_receipt(
        custom, dataset, events=legacy_events, tolerance=custom_policy
    )
    provenance = next(c for c in checks if c.name == "tolerance.provenance")
    assert provenance.ok is False
    assert "no tolerance" in provenance.detail
    assert "tolerance.provenance" in {c.name for c in checks if not c.ok}

    # Non-dict garbage is never ignored.
    garbage_events = EventStore()
    garbage_events.append(
        custom.run_id,
        "run.created",
        "system",
        {"model": "offline-policy", "tolerance": "garbage"},
    )
    garbage_checks = verify_receipt(
        custom, dataset, events=garbage_events, tolerance=custom_policy
    )
    garbage_provenance = next(
        c for c in garbage_checks if c.name == "tolerance.provenance"
    )
    assert garbage_provenance.ok is False
    assert "must be an object" in garbage_provenance.detail

    # A legacy default-policy receipt is accepted when run.created has no tolerance.
    legacy_default = outcome.receipt.model_copy(update={"tolerance": {}}).sealed()
    legacy_checks = verify_receipt(legacy_default, dataset, events=legacy_events)
    legacy_prov = next(c for c in legacy_checks if c.name == "tolerance.provenance")
    assert legacy_prov.ok is True


def test_verifier_renders_sub_cent_tolerance_precisely():
    dataset = demo_dataset()
    filters = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
    sub = SubQuestion(
        id="sq-1", question="What was net revenue?", metric="revenue", filters=filters
    )
    proposal = Proposal(claim="exact", value=97_653.58, sql="SELECT 1")
    verifier = Verifier(
        None,
        Budget(),
        Toolbox(dataset, SQLSandbox(dataset), Budget()),
        tolerance=TolerancePolicy(abs_tolerance=0.005, rel_tolerance_bps=0),
    )
    challenged = verifier.challenge(sub, proposal)
    assert challenged.challenge.agrees is True
    assert "agrees within 0.005." in challenged.challenge.reasoning


def test_bundle_command_preserves_lossless_tolerance_precision():
    from crosscheck.bundle import verification_command

    dataset = demo_dataset()
    outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, dataset, pace_ms=0
    )
    assert outcome.receipt is not None
    policy = TolerancePolicy(abs_tolerance=0.010000456, rel_tolerance_bps=12.345678)
    receipt = outcome.receipt.model_copy(update={"tolerance": policy.to_dict()}).sealed()
    command = verification_command(receipt)
    assert "CROSSCHECK_ABS_TOLERANCE=0.010000456" in command
    assert "CROSSCHECK_REL_TOLERANCE_BPS=12.345678" in command
    tokens = command.split()
    parsed = {
        token.split("=", 1)[0]: token.split("=", 1)[1]
        for token in tokens
        if token.startswith("CROSSCHECK_") and "=" in token
    }
    reparsed = TolerancePolicy(
        abs_tolerance=float(parsed["CROSSCHECK_ABS_TOLERANCE"]),
        rel_tolerance_bps=float(parsed["CROSSCHECK_REL_TOLERANCE_BPS"]),
    )
    assert reparsed == policy


def test_env_change_keeps_legacy_and_default_receipts_verifying(tmp_path, monkeypatch, capsys):
    from fastapi.testclient import TestClient

    from crosscheck import cli
    from crosscheck.api import create_app
    from crosscheck.mcp import MCPServer
    from crosscheck.warehouse import Warehouse

    dataset = demo_dataset()
    custom_settings = Settings(
        abs_tolerance=0.01,
        rel_tolerance_bps=5,
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "var"),
    )
    # CLI with a changed verifier environment still verifies the legacy sample.
    monkeypatch.setattr(cli, "Settings", lambda: custom_settings)
    assert (
        cli.main(
            [
                "verify",
                str(SAMPLE),
                "--dataset",
                str(ROOT / "data" / "demo"),
            ]
        )
        == 0
    )
    assert "RECEIPT VERIFIED" in capsys.readouterr().out

    # A new receipt sealing the default policy also verifies under changed env.
    default_outcome = Orchestrator(Settings(), EventStore(), RunStore()).start(
        QUESTION, dataset, pace_ms=0
    )
    assert default_outcome.receipt is not None
    default_receipt = default_outcome.receipt
    assert default_receipt.tolerance == DEFAULT_TOLERANCE.to_dict()

    warehouse = Warehouse(Path("data/demo"), tmp_path / "warehouse")
    app = create_app(
        custom_settings, EventStore(), RunStore(), warehouse
    )
    with TestClient(app) as client:
        sample = json.loads(SAMPLE.read_text())
        verified_sample = client.post("/api/verify", json={"receipt": sample}).json()
        assert verified_sample["ok"] is True
        verified_default = client.post(
            "/api/verify", json={"receipt": default_receipt.model_dump()}
        ).json()
        assert verified_default["ok"] is True
        health = client.get("/api/health").json()
        assert health["tolerance"] == custom_settings.tolerance_policy().to_dict()
    app.state.manager.shutdown()

    # MCP uses the same configured policy and still verifies legacy/default receipts.
    server = MCPServer(
        Settings(
            abs_tolerance=0.01,
            rel_tolerance_bps=5,
            db_path=str(tmp_path / "mcp.db"),
            data_dir=str(tmp_path / "mcp-var"),
            dataset_path=str(ROOT / "data" / "demo"),
        )
    )
    payload = json.loads(SAMPLE.read_text())
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "verify_receipt", "arguments": {"receipt": payload}},
        }
    )
    assert response is not None
    result = json.loads(response["result"]["content"][0]["text"])
    assert result["ok"] is True


def test_resume_fails_closed_on_invalid_tolerance_and_uses_persisted_policy(tmp_path):
    dataset = demo_dataset()
    settings = Settings(
        db_path=str(tmp_path / "runs.db"),
        data_dir=str(tmp_path / "var"),
        dataset_path=str(ROOT / "data" / "demo"),
    )
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    runs.create_run(
        "run_bad",
        QUESTION,
        "demo",
        {"dataset_sha256": dataset.sha256(), "tolerance": "garbage"},
    )
    outcome = Orchestrator(settings, events, runs).resume("run_bad")
    assert outcome.status is RunStatus.FAILED
    record = runs.get_run("run_bad")
    assert record is not None and record["status"] == RunStatus.FAILED.value
    assert any(
        e.type == "run.failed" and "recorded tolerance" in str(e.payload)
        for e in events.read("run_bad")
    )

    # With no events yet, resume starts under the persisted policy rather than
    # silently using whatever the current environment configures.
    persisted = {"abs_tolerance": 0.02, "rel_tolerance_bps": 7.0}
    runs.create_run(
        "run_resume_policy",
        QUESTION,
        "demo",
        {"dataset_sha256": dataset.sha256(), "tolerance": persisted},
    )
    events, runs = EventStore(settings.db_path), RunStore(settings.db_path)
    resumed = Orchestrator(settings, events, runs).resume("run_resume_policy")
    assert resumed.status is RunStatus.COMPLETED and resumed.receipt is not None
    assert resumed.receipt.tolerance == persisted
    created = next(
        e for e in events.read("run_resume_policy") if e.type == "run.created"
    )
    assert created.payload["tolerance"] == persisted
