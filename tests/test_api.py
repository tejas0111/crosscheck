"""API surface: start a run, stream it, fetch and verify the receipt."""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import Warehouse


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    warehouse = Warehouse(Path("data/demo"), tmp_path_factory.mktemp("datasets"))
    app = create_app(
        Settings(
            allow_local_datasets=True,
            data_dir=str(tmp_path_factory.mktemp("api-state")),
        ),
        EventStore(),
        RunStore(),
        warehouse,
    )
    with TestClient(app) as test_client:
        yield test_client
    app.state.manager.shutdown()


def _start_and_wait(
    client: TestClient, question: str = "What was net revenue in Q3 for enterprise customers?"
) -> str:
    response = client.post("/api/runs", json={"question": question})
    assert response.status_code == 200
    run_id = response.json()["run_id"]
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        record = client.get(f"/api/runs/{run_id}").json()
        if record["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
            return run_id
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_health(client):
    body = client.get("/api/health").json()
    assert body["ok"] is True
    assert body["dataset"] == "demo"
    alias = client.get("/health")
    assert alias.status_code == 200
    assert alias.json() == body


def test_dataset_info(client):
    body = client.get("/api/demo/dataset").json()
    assert body["tables"]["orders"] == 620
    assert len(body["sha256"]) == 64


def test_full_run_over_http(client):
    started = client.post(
        "/api/runs", json={"question": "What was net revenue in Q3 for enterprise customers?"}
    )
    assert started.status_code == 200
    # The record exists as soon as POST returns - it is created before dispatch.
    assert client.get(f"/api/runs/{started.json()['run_id']}").status_code == 200
    run_id = _start_and_wait(client)
    record = client.get(f"/api/runs/{run_id}").json()
    assert record["run"]["status"] == "COMPLETED"
    assert record["answer"]["confidence"] == "verified"
    assert record["answer"]["display"] == "$97,653.58"
    assert record["receipt_hash"]
    assert len(record["claims"]) >= 3


def test_receipt_endpoint_and_verification(client):
    run_id = _start_and_wait(client)
    receipt = client.get(f"/api/runs/{run_id}/receipt").json()
    assert receipt["answer"]["value"] == pytest.approx(97653.58, abs=0.01)
    result = client.post(f"/api/runs/{run_id}/verify").json()
    assert result["ok"] is True
    assert all(check["ok"] for check in result["checks"])
    names = {check["name"] for check in result["checks"]}
    assert "events_hash" in names
    assert "rulings" in names


def test_event_stream_replays_the_run(client):
    run_id = _start_and_wait(client)
    with client.stream("GET", f"/api/runs/{run_id}/events") as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "event: run.created" in body
    assert "event: verdict.rendered" in body
    assert "event: stream.end" in body


def test_unknown_run_is_404(client):
    assert client.get("/api/runs/run_nope").status_code == 404
    assert client.get("/api/runs/run_nope/events").status_code == 404


def test_short_question_is_rejected(client):
    assert client.post("/api/runs", json={"question": "hi"}).status_code == 422


def test_datasets_are_listed(client):
    datasets = client.get("/api/datasets").json()
    assert any(d["name"] == "demo" and d["source"] == "seed" for d in datasets)
    # every seed directory next to the primary one is registered too
    assert any(d["name"] == "demo-saas" for d in datasets)
    # and each dataset says which metrics it can verify
    demo = next(d for d in datasets if d["name"] == "demo")
    saas = next(d for d in datasets if d["name"] == "demo-saas")
    assert set(demo["metrics"]) == {"revenue", "order_count", "aov", "refund_rate"}
    assert saas["metrics"] == ["mrr"]


def _csv_upload(dataset_name: str = "uploaded"):
    dataset = demo_dataset()
    files = []
    for table, rows in dataset.tables.items():
        import csv
        import io

        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        files.append(
            ("files", (f"{table}.csv", buffer.getvalue().encode(), "text/csv"))
        )
    return dataset_name, files


def test_upload_then_run_then_delete(client):
    name, files = _csv_upload()
    response = client.post("/api/datasets", data={"name": name}, files=files)
    assert response.status_code == 201, response.text
    assert response.json()["name"] == name
    assert client.get(f"/api/datasets/{name}").status_code == 200

    created = client.post(
        "/api/runs",
        json={
            "question": "What was net revenue in Q3 for enterprise customers?",
            "dataset": name,
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run_id"]
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        record = client.get(f"/api/runs/{run_id}").json()
        if record["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
            break
        time.sleep(0.05)
    assert record["answer"]["display"] == "$97,653.58"
    assert client.post(f"/api/runs/{run_id}/verify").json()["ok"] is True

    assert client.delete(f"/api/datasets/{name}").status_code == 200
    assert client.get(f"/api/datasets/{name}").status_code == 404


def test_upload_rejects_missing_column(client):
    import csv
    import io

    # deliberately missing 'segment'
    rows = [{"order_id": "O-1", "created_at": "2026-07-02"}]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    response = client.post(
        "/api/datasets",
        data={"name": "broken"},
        files=[
            ("files", ("orders.csv", buffer.getvalue().encode(), "text/csv")),
            ("files", ("order_items.csv", b"order_id,qty,unit_price\nO-1,2,10\n", "text/csv")),
            ("files", ("refunds.csv", b"order_id,amount\nO-1,5\n", "text/csv")),
        ],
    )
    assert response.status_code == 422
    assert "segment" in response.json()["detail"]


def test_upload_rejects_reserved_name(client):
    _, files = _csv_upload("demo")
    assert client.post("/api/datasets", data={"name": "demo"}, files=files).status_code == 422


def test_run_with_unknown_dataset_is_404(client):
    response = client.post(
        "/api/runs", json={"question": "What was net revenue in Q3?", "dataset": "nope"}
    )
    assert response.status_code == 404


# -- operational surface -------------------------------------------------------


@pytest.fixture()
def guarded(tmp_path):
    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(
        Settings(rate_limit=2, api_token="secret"), EventStore(), RunStore(), warehouse
    )
    with TestClient(app) as test_client:
        yield test_client
    app.state.manager.shutdown()


def test_security_and_trace_headers(client):
    response = client.get("/api/health")
    headers = dict(response.headers)
    assert response.headers["X-Content-Type-Options"] == "nosniff", headers
    assert response.headers["X-Frame-Options"] == "DENY", headers
    assert "default-src 'self'" in response.headers["Content-Security-Policy"], headers
    assert response.headers["X-Request-ID"], headers
    assert float(response.headers["X-Response-Time-ms"]) >= 0, headers
    echoed = client.get("/api/health", headers={"X-Request-ID": "abc123"}).headers["X-Request-ID"]
    assert echoed == "abc123", dict(client.get("/api/health").headers)


def test_metrics_and_stats_endpoints(client):
    client.get("/api/health")
    metrics = client.get("/api/metrics")
    assert metrics.status_code == 200
    assert "crosscheck_up 1" in metrics.text
    assert "crosscheck_http_requests_total" in metrics.text
    assert "crosscheck_runs_total" in metrics.text
    stats = client.get("/api/stats").json()
    assert stats["runs"]["receipts"] >= 1
    assert stats["events"]["run.created"] >= 1
    assert stats["process"]["requests"]


def test_mutations_require_the_token_when_configured(guarded):
    payload = {"question": "What was net revenue in Q3 for enterprise customers?"}
    assert guarded.post("/api/runs", json=payload).status_code == 401
    ok = guarded.post("/api/runs", json=payload, headers={"Authorization": "Bearer secret"})
    assert ok.status_code == 200


def test_run_detail_exposes_assurance_and_model_mode(tmp_path):
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(Settings(data_dir=str(tmp_path / "var")), EventStore(), RunStore(), warehouse)
    with TestClient(app) as client:
        run_id = client.post(
            "/api/runs",
            json={"question": "What was net revenue in Q3 for enterprise customers?"},
        ).json()["run_id"]
        deadline = time.monotonic() + 90
        detail = {}
        while time.monotonic() < deadline:
            detail = client.get(f"/api/runs/{run_id}").json()
            if detail["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
                break
            time.sleep(0.05)
        assert detail["assurance"] == "same-snapshot"
        assert detail["model_mode"] == "offline-policy"
        assert detail["external_truth"] is False


def test_health_reports_active_backend_and_oracle_policy(tmp_path):
    pytest.importorskip("psycopg", reason="requires the optional postgres extra")
    import os
    from urllib.parse import urlsplit, urlunsplit

    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    def pg_dsn(name: str) -> str:
        """Use the CI TCP test server when provided, else a local socket."""
        base = os.environ.get("CROSSCHECK_TEST_PG_DSN", "")
        if not base:
            return f"postgresql:///{name}"
        parts = urlsplit(base)
        return urlunsplit((parts.scheme, parts.netloc, f"/{name}", parts.query, parts.fragment))

    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(
        Settings(
            postgres_dsn=pg_dsn("crosscheck_oracle"),
            oracle_pg_dsn=pg_dsn("crosscheck_oracle_bad"),
            require_oracle=True,
        ),
        EventStore(),
        RunStore(),
        warehouse,
    )
    with TestClient(app) as client:
        body = client.get("/api/health").json()
    assert body["warehouse_backend"] == "postgres"
    assert body["oracle_configured"] is True
    assert body["assurance_policy"] == "required"


def test_read_only_token_permits_reads_and_verification_but_not_mutations(tmp_path):
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(
        Settings(api_token="secret", read_token="readonly", data_dir=str(tmp_path / "var")),
        EventStore(),
        RunStore(),
        warehouse,
    )
    reader = {"Authorization": "Bearer readonly"}
    admin = {"Authorization": "Bearer secret"}
    with TestClient(app) as client:
        assert client.get("/api/health", headers=reader).status_code == 200
        assert client.get("/api/runs", headers=reader).status_code == 200
        payload = {"question": "What was net revenue in Q3 for enterprise customers?"}
        assert client.post("/api/runs", json=payload, headers=reader).status_code == 403
        assert client.post("/api/runs", json=payload, headers=admin).status_code == 200
        run_id = client.get("/api/runs", headers=admin).json()[0]["id"]
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            detail = client.get(f"/api/runs/{run_id}", headers=admin).json()
            if detail["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
                break
            time.sleep(0.05)
        assert client.post(f"/api/runs/{run_id}/verify", headers=reader).status_code == 200
        assert client.delete("/api/datasets/demo", headers=reader).status_code == 403


def test_rate_limit_applies_to_mutations(guarded):
    headers = {"Authorization": "Bearer secret"}
    payload = {"question": "What was net revenue in Q3 for enterprise customers?"}
    assert guarded.post("/api/runs", json=payload, headers=headers).status_code == 200
    assert guarded.post("/api/runs", json=payload, headers=headers).status_code == 200
    limited = guarded.post("/api/runs", json=payload, headers=headers)
    assert limited.status_code == 429
    assert limited.headers["Retry-After"]


def test_run_list_returns_parsed_config(client):
    """The list endpoint used to return config as a JSON string; it must be an object."""
    run_id = _start_and_wait(client)
    listed = client.get("/api/runs").json()
    row = next(r for r in listed if r["id"] == run_id)
    assert isinstance(row["config"], dict)
    assert row["config"]["dataset_sha256"]


def test_openapi_documents_typed_responses(client):
    spec = client.get("/api/openapi.json").json()
    schemas = spec["components"]["schemas"]
    for name in (
        "HealthOut",
        "RunDetailOut",
        "RunRecordOut",
        "RunCreatedOut",
        "VerifyOut",
        "Receipt",
        "Event",
        "DatasetOut",
    ):
        assert name in schemas, name

    def ref(path: str, method: str, code: str = "200") -> str:
        content = spec["paths"][path][method]["responses"][code]["content"]
        schema = content["application/json"]["schema"]
        return schema.get("$ref") or schema.get("items", {}).get("$ref", "")

    assert ref("/api/health", "get").endswith("HealthOut")
    assert ref("/api/runs/{run_id}", "get").endswith("RunDetailOut")
    assert ref("/api/runs", "get").endswith("RunRecordOut")
    assert ref("/api/runs/{run_id}/verify", "post").endswith("VerifyOut")
    assert ref("/api/runs/{run_id}/receipt", "get").endswith("Receipt")
    assert ref("/api/runs/{run_id}/events.json", "get").endswith("Event")


# -- idempotency ---------------------------------------------------------------


def test_idempotency_key_replays_the_same_run(client):
    payload = {"question": "What was net revenue in Q3 for enterprise customers?"}
    headers = {"Idempotency-Key": "cycle-replay-1"}
    first = client.post("/api/runs", json=payload, headers=headers).json()
    second = client.post("/api/runs", json=payload, headers=headers).json()
    assert first["run_id"] == second["run_id"]
    assert first["replayed"] is False
    assert second["replayed"] is True
    listed = client.get("/api/runs").json()
    assert sum(1 for run in listed if run["id"] == first["run_id"]) == 1


def test_different_idempotency_keys_create_different_runs(client):
    payload = {"question": "How many orders were there in Q3 for enterprise customers?"}
    a = client.post("/api/runs", json=payload, headers={"Idempotency-Key": "cycle-a"}).json()
    b = client.post("/api/runs", json=payload, headers={"Idempotency-Key": "cycle-b"}).json()
    assert a["run_id"] != b["run_id"]


def test_oversized_idempotency_key_is_rejected(client):
    response = client.post(
        "/api/runs",
        json={"question": "What was net revenue in Q3 for enterprise customers?"},
        headers={"Idempotency-Key": "x" * 129},
    )
    assert response.status_code == 422


def test_idempotency_claim_is_atomic():
    from concurrent.futures import ThreadPoolExecutor

    store = RunStore()
    with ThreadPoolExecutor(max_workers=8) as pool:
        winners = list(pool.map(lambda i: store.claim_idempotency("race", f"run_{i}"), range(8)))
    assert len(set(winners)) == 1
    assert store.lookup_idempotency("race") == winners[0]


def test_runs_are_paginated(client):
    _start_and_wait(client)
    _start_and_wait(client)
    page = client.get("/api/runs", params={"limit": 1, "offset": 0})
    assert page.status_code == 200
    assert len(page.json()) == 1
    assert int(page.headers["X-Total-Count"]) >= 2
    second = client.get("/api/runs", params={"limit": 1, "offset": 1}).json()
    assert second and second[0]["id"] != page.json()[0]["id"]
    assert client.get("/api/runs", params={"limit": 0}).status_code == 422
    assert client.get("/api/runs", params={"offset": -1}).status_code == 422


def test_openapi_documents_typed_errors(client):
    spec = client.get("/api/openapi.json").json()
    assert "ErrorOut" in spec["components"]["schemas"]

    def error_ref(path: str, method: str, code: str) -> str:
        responses = spec["paths"][path][method]["responses"]
        schema = responses[code]["content"]["application/json"]["schema"]
        return schema.get("$ref", "")

    assert error_ref("/api/runs/{run_id}", "get", "404").endswith("ErrorOut")
    assert error_ref("/api/runs", "post", "404").endswith("ErrorOut")
    assert error_ref("/api/runs", "post", "429").endswith("ErrorOut")
    assert error_ref("/api/runs/{run_id}/receipt", "get", "404").endswith("ErrorOut")


def test_event_stream_resumes_from_last_event_id(client):
    """EventSource reconnects with Last-Event-ID; the server must replay from there."""
    run_id = _start_and_wait(client)
    with client.stream(
        "GET", f"/api/runs/{run_id}/events", headers={"Last-Event-ID": "5"}
    ) as response:
        body = "".join(response.iter_text())
    ids = re.findall(r"^id: (\d+)$", body, re.MULTILINE)
    assert ids and int(ids[0]) == 6
    assert "id: 5\n" not in body


def test_run_list_includes_the_verified_answer(client):
    run_id = _start_and_wait(client)
    listed = client.get("/api/runs").json()
    row = next(r for r in listed if r["id"] == run_id)
    assert row["answer"]["display"] == "$97,653.58"
    assert row["answer"]["confidence"] == "verified"


def test_reads_require_the_token_when_configured(guarded):
    headers = {"Authorization": "Bearer secret"}
    assert guarded.get("/api/runs").status_code == 401
    assert guarded.get("/api/datasets").status_code == 401
    assert guarded.get("/api/stats").status_code == 401
    assert guarded.get("/api/runs", headers=headers).status_code == 200
    # Liveness stays reachable so a probe can tell "up" from "unauthorized".
    assert guarded.get("/api/health").status_code == 200


def test_the_token_is_not_taken_from_the_query_string_except_for_sse(guarded):
    headers = {"Authorization": "Bearer secret"}
    payload = {"question": "What was net revenue in Q3 for enterprise customers?"}
    run_id = guarded.post("/api/runs", json=payload, headers=headers).json()["run_id"]
    assert guarded.get(f"/api/runs/{run_id}?token=secret").status_code == 401
    # EventSource cannot set headers, so the stream is the one documented exception.
    assert guarded.get(f"/api/runs/{run_id}/events?token=secret").status_code == 200


def test_dataset_delete_cannot_escape_the_dataset_directory(client, tmp_path):
    precious = tmp_path / "precious"
    precious.mkdir()
    (precious / "keep.txt").write_text("do not delete me")
    response = client.delete("/api/datasets/%2E%2E")
    assert response.status_code in {404, 422}
    assert (precious / "keep.txt").exists()


def _wait_for(client, run_id: str) -> dict:
    import time

    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        response = client.get(f"/api/runs/{run_id}")
        if response.status_code == 200:
            record = response.json()
            if record["run"]["status"] in {"COMPLETED", "ESCALATED", "FAILED"}:
                return record
        elif response.status_code != 404:  # 404: a later part run not created yet
            raise AssertionError(response.text)
        time.sleep(0.05)
    raise AssertionError(f"run {run_id} did not finish")


def test_the_api_runs_every_part_of_a_multi_part_plan(client):
    orchestrator = client.app.state.manager.orchestrator
    original_deps = orchestrator._deps

    def two_part_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.planner.plan

        def plan(question):
            single = real(question)
            first = single.sub_questions[0]
            second = first.model_copy(
                update={
                    "id": "sq-2",
                    "question": "How many orders were there in Q3 for enterprise customers?",
                    "metric": "order_count",
                }
            )
            return single.model_copy(update={"sub_questions": [first, second]})

        deps.planner.plan = plan
        return deps

    orchestrator._deps = two_part_deps  # type: ignore[method-assign]
    try:
        payload = {"question": "What was net revenue in Q3 for enterprise customers?"}
        run_id = client.post("/api/runs", json=payload).json()["run_id"]

        first = _wait_for(client, run_id)
        assert first["run"]["status"] == "COMPLETED"
        part = _wait_for(client, f"{run_id}-p1")
        assert part["run"]["status"] == "COMPLETED"
    finally:
        orchestrator._deps = original_deps  # type: ignore[method-assign]


def test_resume_runs_off_the_request_thread(client):
    """A resume returns immediately and the run finishes in the worker pool."""
    import time

    class Crash(BaseException):
        """Stands in for the process being killed: no exception handler runs."""

    orchestrator = client.app.state.manager.orchestrator
    original_deps = orchestrator._deps
    state = {"crashed": False}

    def flaky_deps(ctx, budget):
        deps = original_deps(ctx, budget)
        real = deps.verifier.challenge

        def challenge(*args, **kwargs):
            if not state["crashed"]:
                state["crashed"] = True
                raise Crash("simulated process death")
            return real(*args, **kwargs)

        deps.verifier.challenge = challenge
        return deps

    orchestrator._deps = flaky_deps  # type: ignore[method-assign]
    try:
        payload = {"question": "What was net revenue in Q3 for enterprise customers?"}
        run_id = client.post("/api/runs", json=payload).json()["run_id"]
        deadline = time.monotonic() + 90
        while not state["crashed"] and time.monotonic() < deadline:
            time.sleep(0.02)
        assert state["crashed"]

        response = client.post(f"/api/runs/{run_id}/resume")
        assert response.status_code == 202
        assert response.json()["status"] == "resuming"
        record = _wait_for(client, run_id)
        assert record["run"]["status"] == "COMPLETED"
        assert record["answer"]["value"] == pytest.approx(97653.58, abs=0.01)
    finally:
        orchestrator._deps = original_deps  # type: ignore[method-assign]


def test_resuming_a_finished_run_is_rejected(client):
    run_id = _start_and_wait(client)
    response = client.post(f"/api/runs/{run_id}/resume")
    assert response.status_code == 409


def test_run_detail_exposes_every_part_of_a_multi_part_question(client):
    """Compound questions run as {id}-p1...; the detail endpoint must list them."""
    started = client.post(
        "/api/runs",
        json={"question": "What was net revenue in Q3 by segment?"},
    )
    assert started.status_code == 200
    run_id = started.json()["run_id"]
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        detail = client.get(f"/api/runs/{run_id}").json()
        if len(detail.get("parts", [])) >= 2 and all(
            part["status"] in {"COMPLETED", "ESCALATED", "FAILED"}
            for part in detail["parts"]
        ):
            break
        time.sleep(0.05)
    assert len(detail["parts"]) == 2
    assert [part["id"] for part in detail["parts"]] == [
        f"{run_id}-p1",
        f"{run_id}-p2",
    ]
    assert all(part["answer"] is not None for part in detail["parts"])


def test_run_detail_reports_whether_the_event_chain_is_intact(client):
    run_id = _start_and_wait(client)
    assert client.get(f"/api/runs/{run_id}").json()["chain_valid"] is True

    events = client.app.state.events
    with events._conn:  # noqa: SLF001 - deliberate tamper in a test
        events._conn.execute(
            "UPDATE events SET payload = ? WHERE run_id = ? AND seq = 2",
            ('{"tampered": true}', run_id),
        )
    assert client.get(f"/api/runs/{run_id}").json()["chain_valid"] is False


def test_dataset_changes_from_a_remote_client_need_a_token(tmp_path):
    """The public demo may be open, but it must not let a stranger delete datasets."""
    from pathlib import Path

    from fastapi.testclient import TestClient

    from crosscheck.api.app import create_app
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(Settings(), EventStore(), RunStore(), warehouse)
    with TestClient(app, client=("203.0.113.5", 1234)) as remote:
        response = remote.delete("/api/datasets/anything")
        assert response.status_code == 403
        assert "CROSSCHECK_API_TOKEN" in response.json()["detail"]
        # reads and runs stay usable for a reviewer
        assert remote.get("/api/health").status_code == 200
    app.state.manager.shutdown()


def test_rate_limiter_prunes_idle_keys():
    from crosscheck.api.middleware import RateLimiter

    limiter = RateLimiter(limit=2, window_s=0.05)
    assert limiter.allow("a")
    assert limiter.allow("b")
    time.sleep(0.31)  # beyond the 5x idle TTL
    assert limiter.allow("c")
    assert list(limiter._hits) == ["c"]


def test_cors_with_origins_set(monkeypatch, tmp_path):
    """When CROSSCHECK_CORS_ORIGINS is set, GET with configured origin includes
    Access-Control-Allow-Origin for that origin and no wildcard by default."""
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    # Arrange: create app with CORS origin configured
    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    origins = "https://tejas0111.github.io,http://localhost:3000"
    app = create_app(
        Settings(
            cors_origins=origins,
            data_dir=str(tmp_path / "var"),
        ),
        EventStore(),
        RunStore(),
        warehouse,
    )
    with TestClient(app) as client:
        # Act: GET with configured origin - should include exact origin
        resp = client.get("/api/health", headers={"Origin": "https://tejas0111.github.io"})
        assert resp.status_code == 200
        assert resp.headers["access-control-allow-origin"] == "https://tejas0111.github.io"

        # Act: GET with origin not in list - should NOT have wildcard
        resp = client.get("/api/health", headers={"Origin": "https://evil.com"})
        origin_header = resp.headers.get("access-control-allow-origin")
        # When origin is not in the allowed list, middleware may drop the header
        # or return it without wildcard. We just verify no wildcard.
        assert origin_header != "*", "Expected no wildcard CORS origin by default"

        # Act: GET with localhost origin
        resp = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
        assert resp.status_code == 200
        assert resp.headers["access-control-allow-origin"] == "http://localhost:3000"

    app.state.manager.shutdown()


@pytest.mark.parametrize("trust_proxy", [False, True])
def test_rate_limiting_can_key_on_forwarded_client_ip(trust_proxy, tmp_path):
    """Behind a trusted proxy, X-Forwarded-For separates client budgets."""
    app = create_app(
        Settings(allow_local_datasets=True, trust_proxy=trust_proxy, rate_limit=1),
        EventStore(),
        RunStore(),
        Warehouse(Path("data/demo"), tmp_path / "datasets"),
    )
    with TestClient(app) as client:
        first = client.post(
            "/api/runs",
            json={"question": "What was net revenue in Q3 for enterprise customers?"},
            headers={"X-Forwarded-For": "203.0.113.7"},
        ).status_code
        second = client.post(
            "/api/runs",
            json={"question": "What was net revenue in Q3 for enterprise customers?"},
            headers={"X-Forwarded-For": "203.0.113.7"},
        ).status_code
        other = client.post(
            "/api/runs",
            json={"question": "What was net revenue in Q3 for enterprise customers?"},
            headers={"X-Forwarded-For": "203.0.113.8"},
        ).status_code
    app.state.manager.shutdown()
    assert first == 200
    assert second == 429
    assert other == (200 if trust_proxy else 429)


def test_localhost_auth_bypass_is_blocked_for_a_proxied_public_host(tmp_path):
    """A localhost reverse proxy must not make remote clients look local."""
    from pathlib import Path

    from fastapi.testclient import TestClient

    from crosscheck.api.app import create_app
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    app = create_app(Settings(), EventStore(), RunStore(), warehouse)
    with TestClient(app, client=("127.0.0.1", 1234)) as local:
        for headers in (
            {"Host": "8000-example.instabox.tech"},
            {"Host": "localhost"},
            {"X-Forwarded-For": "203.0.113.5"},
        ):
            assert local.delete("/api/datasets/anything", headers=headers).status_code == 403
        # Reads stay usable; explicit local opt-in is required for local uploads.
        assert local.get("/api/health").status_code == 200
    app.state.manager.shutdown()


def test_concurrent_event_streams_are_capped(tmp_path):
    """Each SSE connection holds a thread; cap them so the API stays responsive."""
    import threading
    import time
    from pathlib import Path

    from fastapi.testclient import TestClient

    from crosscheck.api.app import create_app
    from crosscheck.config import Settings
    from crosscheck.events import EventStore
    from crosscheck.protocol import RunStatus
    from crosscheck.store import RunStore
    from crosscheck.warehouse import Warehouse

    warehouse = Warehouse(Path("data/demo"), tmp_path / "datasets")
    events = EventStore()
    app = create_app(Settings(max_streams=1), events, RunStore(), warehouse)
    app.state.runs.create_run("run_open", "a question", "demo", {})
    entered = threading.Event()
    release = threading.Event()

    def hold(run_id, version, timeout=1.0):
        entered.set()
        assert release.wait(timeout=30)
        return version

    events.wait_for_change = hold
    with TestClient(app) as client:
        with client.stream("GET", "/api/runs/run_open/events") as first:
            assert first.status_code == 200
            assert entered.wait(timeout=30)
            # Other routes stay responsive; a second stream is refused.
            assert client.get("/api/runs/run_open/events.json").status_code == 200
            assert client.get("/api/runs/run_open/events").status_code == 429
            # Terminate the run so the generator ends and frees its slot.
            app.state.runs.set_status("run_open", RunStatus.COMPLETED)
            release.set()
        # The released slot is reusable once the generator's finally runs.
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if client.get("/api/runs/run_open/events").status_code == 200:
                break
            time.sleep(0.05)
        else:
            pytest.fail("event stream slot was never released")
    app.state.manager.shutdown()
