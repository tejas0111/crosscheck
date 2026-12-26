"""Self-serve control totals: a mismatched GL total vetoes; replacing it accepts."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset

FILTERS = {"segment": "enterprise", "start": "2026-07-01", "end": "2026-09-30"}
QUESTION = "What was net revenue in Q3 for enterprise customers?"


def _control(sha: str, expected: float) -> dict:
    return {
        "dataset_sha256": sha,
        "metric": "revenue",
        "filters": FILTERS,
        "expected": expected,
        "label": "operator GL extract (test)",
    }


def _run(client: TestClient) -> dict:
    response = client.post("/api/runs", json={"question": QUESTION})
    assert response.status_code == 200, response.text
    run_id = response.json()["run_id"]
    deadline = time.monotonic() + 90
    detail: dict = {}
    while time.monotonic() < deadline:
        detail = client.get(f"/api/runs/{run_id}").json()
        if detail["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
            detail["_run_id"] = run_id
            return detail
        time.sleep(0.05)
    raise AssertionError(f"run did not finish: {detail}")


@pytest.fixture
def app_client(tmp_path):
    app = create_app(
        Settings(
            db_path=str(tmp_path / "runs.db"),
            data_dir=str(tmp_path / "state"),
            allow_local_datasets=True,
            reconciliation_path="config/reconciliation.example.json",
        )
    )
    with TestClient(app) as client:
        yield client, tmp_path
    app.state.manager.shutdown()


def test_control_total_vetoes_then_replacement_accepts_and_verifies(app_client):
    client, tmp_path = app_client
    sha = demo_dataset().sha256()
    saved = client.post("/api/reconciliation/totals", json=_control(sha, 100000.0))
    assert saved.status_code == 201, saved.text
    assert saved.json()["expected"] == 100000.0
    assert (tmp_path / "state" / "reconciliation.json").is_file()

    vetoed = _run(client)
    assert vetoed["run"]["status"] == "ESCALATED"
    assert vetoed["answer"] is None
    reason = vetoed["escalation"]["reason"]
    assert "labelled reconciliation control total (100,000.00)" in reason
    assert "source: operator GL extract (test)" in reason
    assert "synthetic" not in reason  # runtime totals are operator-supplied, not demo fixtures

    # Replacing the same dataset/metric/filter slice must not create a duplicate,
    # and the runtime total takes precedence over the shipped example file.
    replaced = client.post("/api/reconciliation/totals", json=_control(sha, 97653.58))
    assert replaced.status_code == 201
    totals = client.get("/api/reconciliation/totals").json()["totals"]
    matching = [t for t in totals if t["dataset_sha256"] == sha and t["filters"] == FILTERS]
    assert len(matching) == 1 and matching[0]["expected"] == pytest.approx(97653.58)
    # The shipped demo ledger fixture (midmarket) remains listed alongside runtime totals.
    assert any(
        t["metric"] == "revenue" and t["filters"].get("segment") == "midmarket"
        for t in totals
    )

    accepted = _run(client)
    assert accepted["run"]["status"] == "COMPLETED", accepted
    assert accepted["answer"]["value"] == pytest.approx(97653.58, abs=0.01)
    receipt = client.get(f"/api/runs/{accepted['_run_id']}/receipt").json()
    assert receipt["reconciliation_expected"] == pytest.approx(97653.58)
    verified = client.post(f"/api/runs/{accepted['_run_id']}/verify").json()
    assert verified["ok"] is True, verified
    external = next(c for c in verified["checks"] if c["name"] == "reconciliation.external")
    assert external["ok"] is True
    assert "sealed labelled control total 97,653.58" in external["detail"]

    # Changing the live control total later must block new runs but not rewrite the
    # evidence sealed in an older receipt.
    moved = client.post("/api/reconciliation/totals", json=_control(sha, 123456.0))
    assert moved.status_code == 201
    old_still = client.post(f"/api/runs/{accepted['_run_id']}/verify").json()
    assert old_still["ok"] is True, old_still
    new_run = _run(client)
    assert new_run["run"]["status"] == "ESCALATED"
    assert "123,456.00" in new_run["escalation"]["reason"]


def test_control_total_validation(app_client):
    client, _ = app_client
    sha = demo_dataset().sha256()
    unknown = client.post("/api/reconciliation/totals", json=_control("0" * 64, 1.0))
    assert unknown.status_code == 404
    bad_filter = _control(sha, 1.0) | {"filters": {"quarter": "Q3"}}
    assert client.post("/api/reconciliation/totals", json=bad_filter).status_code == 422
    nan = _control(sha, 1.0) | {"expected": "NaN"}
    assert client.post("/api/reconciliation/totals", json=nan).status_code == 422


def test_control_total_registration_is_gated_without_token_or_local_flag(tmp_path):
    app = create_app(
        Settings(db_path=str(tmp_path / "runs.db"), data_dir=str(tmp_path / "state"))
    )
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/reconciliation/totals", json=_control(demo_dataset().sha256(), 1.0)
            )
            assert response.status_code == 403
            assert "dataset and metric-contract" in response.json()["detail"]
    finally:
        app.state.manager.shutdown()


def test_scoped_admin_cannot_touch_out_of_scope_controls_or_contracts(tmp_path):
    from crosscheck.dataset import demo_saas_dataset

    app = create_app(
        Settings(
            db_path=str(tmp_path / "runs.db"),
            data_dir=str(tmp_path / "state"),
            allow_local_datasets=True,
            tokens="root:admin:tokA,scoped:admin:tokS@demo",
            reconciliation_path="config/reconciliation.example.json",
        )
    )
    admin = {"Authorization": "Bearer tokA"}
    scoped = {"Authorization": "Bearer tokS"}
    demo_sha = demo_dataset().sha256()
    saas_sha = demo_saas_dataset().sha256()
    try:
        with TestClient(app) as client:
            # A scoped admin cannot set a control total for another dataset's hash.
            denied = client.post(
                "/api/reconciliation/totals",
                json=_control(saas_sha, 1.0),
                headers=scoped,
            )
            assert denied.status_code == 403
            assert client.get("/api/datasets", headers=scoped).json()
            allowed = client.post(
                "/api/reconciliation/totals",
                json=_control(demo_sha, 97653.58),
                headers=scoped,
            )
            assert allowed.status_code == 201
            # Out-of-scope entries are neither listed nor set by a scoped token.
            assert client.post(
                "/api/reconciliation/totals", json=_control(saas_sha, 2.0), headers=admin
            ).status_code == 201
            listed = client.get("/api/reconciliation/totals", headers=scoped).json()["totals"]
            shas = {item["dataset_sha256"] for item in listed}
            assert demo_sha in shas and saas_sha not in shas
            # Global metric contracts are not writable by a dataset-scoped token.
            contract = {
                "metrics": [
                    {
                        "name": "scoped_denied_metric",
                        "requires": ["orders"],
                        "filter_table": "orders",
                        "first_pass_sql": "SELECT COUNT(*) AS value FROM orders WHERE {filters}",
                        "independent": {"table": "orders", "op": "count"},
                        "keywords": ["scoped denied"],
                    }
                ]
            }
            blocked = client.post("/api/metrics/contracts", json=contract, headers=scoped)
            assert blocked.status_code == 403
    finally:
        app.state.manager.shutdown()
