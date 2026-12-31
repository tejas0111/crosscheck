"""HTTP API: run management, live event stream, datasets and receipt verification."""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    Response,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..bundle import render_report_html, verification_bundle, verification_command
from ..config import Settings
from ..dataset import Dataset
from ..events import EventStore
from ..metric_contracts import (
    ContractError,
    commit_contracts,
    declared_metric_names,
    load_contracts,
    prepare_contracts,
)
from ..metrics import UnsupportedDataset, custom_metrics, pack_for
from ..models import Event, Receipt, RunStatus, sha256_text
from ..orchestrator import Orchestrator, RunOutcome
from ..receipts import Check, verify_receipt
from ..refusals import build_refusal
from ..store import RunStore, substantive_events
from ..warehouse import MAX_UPLOAD_BYTES, DatasetError, Warehouse
from .middleware import GovernanceMiddleware, Metrics, RateLimiter
from .schemas import (
    ControlTotalIn,
    ControlTotalListOut,
    ControlTotalOut,
    DatasetDeletedOut,
    DatasetOut,
    DemoDatasetOut,
    ErrorOut,
    HealthOut,
    MetricContractRegisteredOut,
    MetricContractsOut,
    ResumeOut,
    RunCreatedOut,
    RunDetailOut,
    RunRecordOut,
    SealReceiptOut,
    VerifyBatchIn,
    VerifyBatchOut,
    VerifyOut,
    VerifyReceiptIn,
)

# Declared on routes so the OpenAPI contract covers failures, not just successes.
NOT_FOUND: dict = {404: {"model": ErrorOut, "description": "Not found"}}
MUTATION_ERRORS: dict = {
    401: {"model": ErrorOut, "description": "Missing or invalid bearer token"},
    404: {"model": ErrorOut, "description": "Unknown dataset"},
    429: {"model": ErrorOut, "description": "Rate limit exceeded"},
}

_API_DOCS_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Crosscheck - API reference</title>
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/styles.css">
<link rel="stylesheet" href="/assets/api-docs.css">
</head>
<body>
<main class="api-page" id="main">
<p class="eyebrow">Crosscheck · API reference</p>
<h1>Every operation in the OpenAPI schema.</h1>
<p class="lede small muted">Rendered locally from <code>/api/openapi.json</code>.
The same JSON works with any OpenAPI client; the Python SDK and MCP server are described
in <code>docs/sdk.md</code> and <code>docs/mcp.md</code>.</p>
<div class="api-toolbar">
<label class="sr-only" for="api-filter">Filter endpoints</label>
<input id="api-filter" type="search" autocomplete="off"
placeholder="Filter by path, method or summary...">
<span id="api-count" class="small muted" role="status"></span>
</div>
<div id="api-list"><p class="muted">Loading the OpenAPI schema...</p></div>
</main>
<script src="/assets/api-docs.js" defer></script>
</body>
</html>
"""

TERMINAL = {
    RunStatus.COMPLETED.value,
    RunStatus.ESCALATED.value,
    RunStatus.FAILED.value,
}


def _allowed(request: Request, dataset: str) -> bool:
    scopes = getattr(request.state, "scopes", None)
    return scopes is None or dataset in scopes


def _require_dataset(request: Request, dataset: str) -> None:
    if not _allowed(request, dataset):
        raise HTTPException(status_code=403, detail="dataset is outside this token's scope")


class RunRequest(BaseModel):
    question: str = Field(min_length=8, max_length=500)
    dataset: str = Field(default="demo", max_length=41)
    pace_ms: int = Field(default=0, ge=0, le=2000)


class RunManager:
    """Runs the orchestrator off the request thread so SSE can stream it live."""

    def __init__(
        self, orchestrator: Orchestrator, warehouse: Warehouse, workers: int = 2
    ) -> None:
        self.orchestrator = orchestrator
        self.warehouse = warehouse
        self.pool = ThreadPoolExecutor(
            max_workers=max(1, workers), thread_name_prefix="crosscheck-run"
        )
        self._resuming: set[str] = set()
        self._resume_lock = threading.Lock()

    def submit(
        self, request: RunRequest, run_id: str | None = None, actor: str | None = None
    ) -> str:
        dataset = self.warehouse.get(request.dataset)  # raises DatasetError if unknown
        run_id = run_id or f"run_{uuid.uuid4().hex[:12]}"
        # Create the record before dispatching: POST latency must not depend on how busy
        # the worker pool is. The orchestrator sees the record already exists.
        self.orchestrator.runs.create_run(
            run_id, request.question, dataset.name, self.orchestrator.config_for(dataset)
        )
        self.pool.submit(self._execute, run_id, request.question, request.pace_ms, dataset, actor)
        return run_id

    def submit_resume(self, run_id: str, actor: str | None = None) -> bool:
        """Queue a resume; False if one is already in flight for this run."""
        with self._resume_lock:
            if run_id in self._resuming:
                return False
            self._resuming.add(run_id)
        self.pool.submit(self._resume, run_id, actor)
        return True

    def _resume(self, run_id: str, actor: str | None = None) -> RunOutcome | None:
        try:
            return self.orchestrator.resume(run_id, actor=actor)
        except Exception:  # noqa: BLE001 - already recorded as run.failed events
            return None
        finally:
            with self._resume_lock:
                self._resuming.discard(run_id)

    def _execute(
        self, run_id: str, question: str, pace_ms: int, dataset: Dataset, actor: str | None = None
    ) -> list[RunOutcome] | None:
        try:
            # A multi-part plan runs each part as its own verified run, in order; the
            # parts are {run_id}-p1, -p2 ... and the first run's plan lists them.
            if actor:
                return self.orchestrator.start_all(
                    question, dataset, pace_ms=pace_ms, run_id=run_id, actor=actor
                )
            return self.orchestrator.start_all(
                question, dataset, pace_ms=pace_ms, run_id=run_id
            )
        except Exception:  # noqa: BLE001 - already recorded as run.failed events
            return None

    def shutdown(self) -> None:
        self.pool.shutdown(wait=True)


def default_warehouse(settings: Settings) -> Warehouse:
    seed = Path(settings.dataset_path)
    return Warehouse(
        seed_dir=seed,
        runtime_dir=settings.workspace_data_dir / "datasets",
        # Dataset.load_csvs names a CSV directory by its stem; the warehouse must
        # register that same name so /api/runs/{id}/verify can find the seed later.
        seed_name=seed.stem,
    )


def create_app(
    settings: Settings | None = None,
    events: EventStore | None = None,
    runs: RunStore | None = None,
    warehouse: Warehouse | None = None,
) -> FastAPI:
    settings = settings or Settings()
    tokens = settings.parsed_tokens()
    contracts_path = settings.workspace_data_dir / "metric_contracts.json"
    if contracts_path.is_file():
        try:
            load_contracts(contracts_path)
        except ContractError as exc:
            raise RuntimeError(f"saved metric contracts are invalid: {exc}") from exc
    contract_lock = threading.Lock()
    events = events or EventStore(settings.workspace_db_path)
    runs = runs or RunStore(settings.workspace_db_path)
    warehouse = warehouse or default_warehouse(settings)
    # Auto DuckDB is resolved per dataset at run/verify time; pinning the
    # default dataset's file here made every other dataset query demo tables.
    settings = replace(settings, auto_duckdb=True)
    orchestrator = Orchestrator(settings, events, runs, warehouse=warehouse)
    manager = RunManager(orchestrator, warehouse, settings.run_workers)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # A process killed mid-run leaves a non-terminal record and event log behind.
        # Reconcile those orphans from their WAL on startup instead of letting them
        # stay stuck in CHALLENGING/DISPUTED forever. resume() re-verifies the event
        # chain and dataset hash, so it fails closed on tampered or stale runs.
        offset = 0
        while True:
            batch = runs.list_runs(limit=100, offset=offset)
            for record in batch:
                if record.get("status") not in TERMINAL:
                    manager.submit_resume(record["id"])
            if len(batch) < 100:
                break
            offset += 100
        yield
        manager.shutdown()

    app = FastAPI(
        lifespan=lifespan,
        title="Crosscheck",
        version="0.1.0",
        # Served locally from web/assets (no CDN): the strict CSP blocks
        # Swagger UI's external scripts/styles, so /api/docs is our own page.
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.events = events
    app.state.runs = runs
    app.state.orchestrator = orchestrator
    app.state.manager = manager
    app.state.warehouse = warehouse
    metrics = Metrics()
    app.state.metrics = metrics
    app.add_middleware(
        GovernanceMiddleware,
        metrics=metrics,
        limiter=RateLimiter(limit=settings.rate_limit),
        api_token=settings.api_token,
        tokens=tokens,
        read_token=settings.read_token,
        allow_local_datasets=settings.allow_local_datasets,
        trust_proxy=settings.trust_proxy,
    )

    # Add CORS middleware only when CROSSCHECK_CORS_ORIGINS is set (non-empty).
    # This allows GitHub Pages deployments to call the Railway backend without
    # browser CORS errors, while preserving the current same-origin behavior
    # when the env var is not configured.
    if settings.cors_origins:
        allowed_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_methods=["GET", "POST", "DELETE", "OPTIONS", "HEAD"],
            allow_headers=["Authorization", "Content-Type"],
            allow_credentials=False,
        )

    web = Path(settings.web_dir)

    # -- pages -----------------------------------------------------------------
    @app.get("/", include_in_schema=False)
    def landing(request: Request) -> Response:
        # Absolute URLs for Open Graph, without hard-coding an ephemeral host.
        html = (web / "index.html").read_text(encoding="utf-8")
        html = html.replace("{{BASE_URL}}", str(request.base_url).rstrip("/"))
        return Response(html, media_type="text/html")

    @app.get("/console", include_in_schema=False)
    def console() -> Response:
        html = (web / "console.html").read_text(encoding="utf-8")
        # Anonymous dataset/contract/control mutations are only allowed on a trusted
        # local/review deployment; say so on the work surface when that mode is on.
        sandbox_mode = (
            settings.allow_local_datasets and not settings.api_token and not tokens
        )
        if sandbox_mode:
            html = html.replace(
                "<!--SANDBOX_NOTE-->",
                '<div class="wrap"><p class="sandbox-note" role="status">'
                "<strong>Disposable review sandbox.</strong> Dataset uploads, metric "
                "contracts and control totals are unauthenticated here and disappear "
                "when the sandbox stops. Durable deployments set "
                "<code>CROSSCHECK_API_TOKEN</code>.</p></div>",
            )
        return Response(html, media_type="text/html")

    @app.get("/runs", include_in_schema=False)
    def runs_page() -> FileResponse:
        return FileResponse(web / "runs.html")

    @app.get("/verify", include_in_schema=False)
    def verify_page() -> FileResponse:
        return FileResponse(web / "verify.html")

    @app.get("/demo", include_in_schema=False)
    @app.get("/demo/", include_in_schema=False)
    def demo_page() -> FileResponse:
        """The static replay/demo page, also served by the backend (footer link)."""
        return FileResponse(web / "demo.html")

    @app.get("/robots.txt", include_in_schema=False)
    def robots(request: Request) -> PlainTextResponse:
        base = str(request.base_url).rstrip("/")
        return PlainTextResponse(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")

    @app.get("/sitemap.xml", include_in_schema=False)
    def sitemap(request: Request) -> Response:
        base = str(request.base_url).rstrip("/")
        pages = [
            "/",
            "/console",
            "/demo/",
            "/runs",
            "/verify",
            "/guide",
            "/guide/getting-started",
            "/guide/concepts",
            "/guide/architecture",
            "/guide/reference",
            "/guide/tutorial",
        ]
        body = "".join(f"<url><loc>{base}{page}</loc></url>" for page in pages)
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f"{body}</urlset>"
        )
        return Response(content=xml, media_type="application/xml")

    @app.exception_handler(404)
    async def not_found(request: Request, _exc: Any) -> Response:
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "not found"}, status_code=404)
        page = web / "404.html"
        if page.exists():
            return FileResponse(page, status_code=404)
        return JSONResponse({"detail": "not found"}, status_code=404)

    @app.get("/guide", include_in_schema=False)
    def guide() -> FileResponse:
        return FileResponse(web / "docs" / "index.html")

    @app.get("/guide/{page}", include_in_schema=False)
    def guide_page(page: str) -> FileResponse:
        if not page.replace("-", "").isalnum():
            raise HTTPException(status_code=404)
        target = web / "docs" / f"{page}.html"
        if not target.exists():
            raise HTTPException(status_code=404)
        return FileResponse(target)

    # -- reconciliation control totals -----------------------------------------
    def _runtime_oracle() -> tuple[dict[str, Any] | None, Dataset | None]:
        """The persisted runtime oracle selection and its dataset, if available."""
        from ..oracle_config import load_oracle_config

        config = load_oracle_config(settings.workspace_data_dir)
        if config is None:
            return None, None
        dataset = None
        try:
            dataset = warehouse.get(config["dataset"])
        except Exception:  # noqa: BLE001 - a removed dataset leaves the oracle unavailable
            dataset = None
        return config, dataset

    def _dataset_by_sha(sha: str) -> Dataset | None:
        _config, runtime_dataset = _runtime_oracle()
        if runtime_dataset is not None and runtime_dataset.sha256() == sha:
            return runtime_dataset
        env_oracle = settings.load_oracle()
        if env_oracle is not None and env_oracle.sha256() == sha:
            return env_oracle
        for info in warehouse.list():
            if getattr(info, "sha256", "") == sha:
                try:
                    return warehouse.get(info.name)
                except Exception:  # noqa: BLE001 - fall through to None
                    return None
        return None

    @app.get("/api/reconciliation/totals", response_model=ControlTotalListOut)
    def list_control_totals(request: Request) -> dict[str, Any]:
        totals: list[dict[str, Any]] = []
        scopes = getattr(request.state, "scopes", None)
        names_by_sha = {info.sha256: info.name for info in warehouse.list()}
        for digest, entries in settings.reconciliation_totals().items():
            if not isinstance(entries, list):
                continue
            if scopes is not None:
                dataset_name = names_by_sha.get(str(digest))
                if dataset_name is None or dataset_name not in scopes:
                    continue
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                raw_expected = entry.get("expected")
                if raw_expected is None:
                    continue  # malformed operator entry: skip rather than 500
                try:
                    expected = float(raw_expected)
                except (TypeError, ValueError):
                    continue  # malformed operator entry: skip rather than 500
                totals.append(
                    {
                        "dataset_sha256": str(digest),
                        "metric": str(entry.get("metric", "")),
                        "filters": {
                            str(k): str(v)
                            for k, v in (entry.get("filters") or {}).items()
                        },
                        "expected": expected,
                        "label": str(entry.get("label") or entry.get("note") or ""),
                    }
                )
        return {"totals": totals}

    @app.post(
        "/api/reconciliation/totals",
        status_code=201,
        response_model=ControlTotalOut,
        responses=MUTATION_ERRORS,
    )
    def set_control_total(payload: ControlTotalIn, request: Request) -> dict[str, Any]:
        """Bind a dataset/metric/filter slice to an operator-supplied control total.

        A disagreement blocks publication (escalation, no receipt); a match is checked
        again by receipt verification (`reconciliation.external`).
        """
        info = next(
            (item for item in warehouse.list() if item.sha256 == payload.dataset_sha256),
            None,
        )
        if info is None:
            raise HTTPException(
                status_code=404,
                detail=f"unknown dataset sha256 {payload.dataset_sha256[:16]}...",
            )
        _require_dataset(request, info.name)
        bad = set(payload.filters) - {"segment", "start", "end", "status", "region"}
        if bad:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"unsupported filter keys {sorted(bad)}; use "
                    "segment/start/end/status/region"
                ),
            )
        entry = {
            "metric": payload.metric,
            "filters": dict(payload.filters),
            "expected": float(payload.expected),
            "label": payload.label,
        }
        runtime_path = settings.workspace_data_dir / "reconciliation.json"
        with contract_lock:
            stored: dict[str, Any] = {}
            if runtime_path.is_file():
                try:
                    loaded = json.loads(runtime_path.read_text(encoding="utf-8"))
                    if not isinstance(loaded, dict):
                        raise ValueError("not an object")
                    stored = loaded
                except (OSError, ValueError) as exc:
                    raise HTTPException(
                        status_code=500,
                        detail=f"stored control totals are unreadable: {exc}",
                    ) from exc
            entries = [
                item
                for item in stored.get(payload.dataset_sha256, [])
                if not (
                    isinstance(item, dict)
                    and item.get("metric") == payload.metric
                    and (item.get("filters") or {}) == payload.filters
                )
            ]
            entries.append(entry)
            stored[payload.dataset_sha256] = entries
            runtime_path.parent.mkdir(parents=True, exist_ok=True)
            temp = runtime_path.with_name(f".{runtime_path.name}.{uuid.uuid4().hex}.tmp")
            try:
                temp.write_text(
                    json.dumps(stored, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                temp.replace(runtime_path)
            finally:
                temp.unlink(missing_ok=True)
        return {"dataset_sha256": payload.dataset_sha256, **entry}

    # -- metric contracts ------------------------------------------------------
    def _contract_catalog() -> list[dict[str, Any]]:
        return [
            {
                "name": definition.name,
                "label": definition.label,
                "unit": definition.unit,
                "requires": sorted(definition.tables),
                "keywords": list(definition.keywords),
            }
            for definition in custom_metrics()
        ]

    @app.get("/api/metrics/contracts", response_model=MetricContractsOut)
    def list_metric_contracts() -> dict[str, Any]:
        return {"metrics": _contract_catalog()}

    @app.post(
        "/api/metrics/contracts",
        status_code=201,
        response_model=MetricContractRegisteredOut,
        responses=MUTATION_ERRORS,
    )
    def add_metric_contract(
        request: Request,
        payload: dict[str, Any] = Body(...),  # noqa: B008 - FastAPI dependency pattern
    ) -> dict[str, Any]:
        """Declare a metric pair (SQL template + independent row walk) at runtime."""
        if getattr(request.state, "scopes", None) is not None:
            raise HTTPException(
                status_code=403,
                detail="scoped token cannot register global metric contracts",
            )
        try:
            with contract_lock:
                raw_metrics, definitions, pending = prepare_contracts(payload)
                merged: dict[str, dict[str, Any]] = {}
                if contracts_path.is_file():
                    try:
                        previous = json.loads(contracts_path.read_text(encoding="utf-8"))
                        merged = {
                            item["name"]: item
                            for item in previous.get("metrics", [])
                            if isinstance(item, dict) and isinstance(item.get("name"), str)
                        }
                    except (OSError, json.JSONDecodeError) as exc:
                        raise HTTPException(
                            status_code=500,
                            detail=f"saved metric contract file is unreadable: {exc}",
                        ) from exc
                for item in raw_metrics:
                    merged[item["name"]] = item
                contracts_path.parent.mkdir(parents=True, exist_ok=True)
                previous_bytes = (
                    contracts_path.read_bytes() if contracts_path.is_file() else None
                )
                temp = contracts_path.with_name(f".{contracts_path.name}.{uuid.uuid4().hex}.tmp")
                try:
                    temp.write_text(
                        json.dumps(
                            {"metrics": [merged[name] for name in sorted(merged)]},
                            indent=2,
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                    temp.replace(contracts_path)
                finally:
                    temp.unlink(missing_ok=True)
                try:
                    names = commit_contracts(definitions, pending, raw_metrics)
                except ContractError:
                    # Keep memory and disk consistent if registration unexpectedly fails.
                    if previous_bytes is None:
                        contracts_path.unlink(missing_ok=True)
                    else:
                        contracts_path.write_bytes(previous_bytes)
                    raise
        except ContractError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"registered": names, "metrics": _contract_catalog()}

    # -- datasets --------------------------------------------------------------
    def _with_metrics(info: Any) -> dict[str, Any]:
        try:
            metrics = list(pack_for(info.tables).metrics)
        except UnsupportedDataset:
            metrics = []
        return {**info.to_dict(), "metrics": metrics}

    @app.get("/api/oracle")
    def get_oracle() -> dict[str, Any]:
        config, dataset = _runtime_oracle()
        if config is not None:
            return {
                "source": "runtime",
                "dataset": config["dataset"],
                "sha256": dataset.sha256() if dataset is not None else "",
                "available": dataset is not None,
                "required": bool(config.get("required", True)),
            }
        if settings.oracle_dataset or settings.oracle_pg_dsn:
            return {
                "source": "env",
                "dataset": settings.oracle_dataset or "postgres",
                "sha256": "",
                "available": True,
                "required": settings.require_oracle,
            }
        return {
            "source": "none",
            "dataset": "",
            "sha256": "",
            "available": False,
            "required": settings.require_oracle,
        }

    @app.post("/api/oracle")
    def set_oracle(
        request: Request,
        payload: dict[str, Any] = Body(...),  # noqa: B008 - FastAPI dependency pattern
    ) -> dict[str, Any]:
        """Nominate one uploaded dataset as the workspace's independent oracle."""
        if getattr(request.state, "scopes", None) is not None:
            raise HTTPException(
                status_code=403,
                detail="scoped token cannot set the workspace oracle",
            )
        name = payload.get("dataset")
        if not isinstance(name, str) or not name:
            raise HTTPException(status_code=422, detail="dataset name is required")
        if not warehouse.exists(name):
            raise HTTPException(status_code=404, detail=f"unknown dataset {name!r}")
        from ..oracle_config import save_oracle_config

        config = save_oracle_config(
            settings.workspace_data_dir, name, required=bool(payload.get("required", True))
        )
        dataset = warehouse.get(name)
        return {
            "source": "runtime",
            "dataset": config["dataset"],
            "sha256": dataset.sha256(),
            "available": True,
            "required": config["required"],
        }

    @app.delete("/api/oracle")
    def delete_oracle(request: Request) -> dict[str, Any]:
        if getattr(request.state, "scopes", None) is not None:
            raise HTTPException(
                status_code=403,
                detail="scoped token cannot clear the workspace oracle",
            )
        from ..oracle_config import clear_oracle_config

        cleared = clear_oracle_config(settings.workspace_data_dir)
        env_set = bool(settings.oracle_dataset or settings.oracle_pg_dsn)
        return {"cleared": cleared, "source": "env" if env_set else "none"}

    @app.get("/api/datasets", response_model=list[DatasetOut])
    def list_datasets(request: Request) -> list[dict[str, Any]]:
        return [_with_metrics(info) for info in warehouse.list() if _allowed(request, info.name)]

    @app.get("/api/datasets/{name}", response_model=DatasetOut, responses=NOT_FOUND)
    def get_dataset(name: str, request: Request) -> dict[str, Any]:
        _require_dataset(request, name)
        for info in warehouse.list():
            if info.name == name:
                return _with_metrics(info)
        raise HTTPException(status_code=404, detail=f"unknown dataset {name!r}")

    @app.post("/api/datasets", status_code=201, response_model=DatasetOut)
    async def upload_dataset(
        name: str = Form(..., min_length=2, max_length=41),
        files: list[UploadFile] = File(...),  # noqa: B008 - FastAPI dependency pattern
        overwrite: bool = Form(False),
    ) -> dict[str, Any]:
        # Reserved seed name "demo" gets the warehouse's 422; only an existing
        # user-uploaded dataset triggers the explicit 409 overwrite guard.
        if (
            name != "demo"
            and not overwrite
            and any(info.name == name for info in warehouse.list())
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"dataset {name!r} already exists; choose another name or pass "
                    "overwrite=true to replace it"
                ),
            )
        contents: dict[str, bytes] = {}
        remaining = MAX_UPLOAD_BYTES
        for upload in files:
            filename = Path(upload.filename or "upload.csv").name
            if filename in contents:
                raise HTTPException(
                    status_code=422, detail=f"duplicate table {Path(filename).stem!r}"
                )
            # Read with a strict remaining budget so an oversized upload cannot
            # allocate the whole file in memory before the warehouse rejects it.
            chunk = await upload.read(remaining + 1)
            if len(chunk) > remaining:
                raise HTTPException(
                    status_code=422,
                    detail=f"upload exceeds the {MAX_UPLOAD_BYTES:,}-byte limit",
                )
            remaining -= len(chunk)
            contents[filename] = chunk
        try:
            info = warehouse.save_upload(name, contents)
        except DatasetError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _with_metrics(info)

    @app.delete("/api/datasets/{name}", response_model=DatasetDeletedOut, responses=NOT_FOUND)
    def delete_dataset(name: str) -> dict[str, str]:
        try:
            deleted = warehouse.delete(name)
        except DatasetError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if not deleted:
            raise HTTPException(status_code=404, detail=f"unknown dataset {name!r}")
        return {"deleted": name}

    # -- api -------------------------------------------------------------------
    @app.get("/api/whoami")
    def whoami(request: Request) -> dict[str, str | list[str]]:
        scopes = getattr(request.state, "scopes", None)
        return {
            "scopes": sorted(scopes) if scopes is not None else "all",
            "actor": getattr(request.state, "actor", ""),
            "role": getattr(request.state, "role", ""),
        }

    @app.get("/api/docs", include_in_schema=False)
    def api_docs() -> HTMLResponse:
        """Self-hosted API reference built from /api/openapi.json (CSP-safe)."""
        return HTMLResponse(_API_DOCS_HTML)

    def _warehouse_backend() -> str:
        if settings.postgres_dsn:
            return "postgres"
        if settings.duckdb_path:
            return "duckdb"
        if not settings.auto_duckdb_enabled():
            return "in-memory-sqlite"
        try:
            import duckdb  # noqa: F401 - probe the automatic engine
        except ImportError:
            return "in-memory-sqlite"
        return "duckdb"

    @app.get("/api/health", response_model=HealthOut)
    def health() -> dict[str, Any]:
        default = warehouse.default()
        runtime_config, _runtime_dataset = _runtime_oracle()
        oracle_configured = bool(
            runtime_config is not None or settings.oracle_dataset or settings.oracle_pg_dsn
        )
        required = bool(
            settings.require_oracle
            or (runtime_config is not None and runtime_config.get("required", True))
        )
        return {
            "ok": True,
            "dataset": default.name,
            "dataset_sha256": default.sha256(),
            "datasets": len(warehouse.list()),
            "model": "online" if settings.online_model else "offline-policy",
            "model_name": settings.model_name if settings.online_model else "offline-policy",
            "warehouse_backend": _warehouse_backend(),
            "oracle_configured": oracle_configured,
            "assurance_policy": "required" if required else "optional",
            "declared_metrics": len(declared_metric_names()),
            "tolerance": settings.tolerance_policy().to_dict(),
        }

    @app.get("/health", include_in_schema=False)
    def health_alias() -> dict[str, Any]:
        """Liveness alias used by container/load-balancer probes."""
        return health()

    @app.get("/api/stats")
    def stats() -> dict[str, Any]:
        return {
            "process": metrics.snapshot(),
            "runs": runs.summary(),
            "events": events.counts_by_type(),
            "datasets": len(warehouse.list()),
        }

    @app.get("/api/metrics", response_class=PlainTextResponse)
    def prometheus_metrics() -> str:
        lines = [metrics.prometheus().rstrip()]
        summary = runs.summary()
        lines += [
            "# HELP crosscheck_runs_total Runs by status",
            "# TYPE crosscheck_runs_total gauge",
        ]
        for status, count in sorted(summary["runs_by_status"].items()):
            lines.append(f'crosscheck_runs_total{{status="{status}"}} {count}')
        lines += [
            "# HELP crosscheck_receipts_total Sealed receipts",
            "# TYPE crosscheck_receipts_total gauge",
            f"crosscheck_receipts_total {summary['receipts']}",
            "# HELP crosscheck_events_total Events by type",
            "# TYPE crosscheck_events_total counter",
        ]
        for type_, count in sorted(events.counts_by_type().items()):
            lines.append(f'crosscheck_events_total{{type="{type_}"}} {count}')
        return "\n".join(lines) + "\n"

    @app.get("/api/demo/dataset", response_model=DemoDatasetOut)
    def demo_dataset_info(request: Request) -> dict[str, Any]:
        dataset = warehouse.default()
        _require_dataset(request, dataset.name)
        return {
            "name": dataset.name,
            "sha256": dataset.sha256(),
            "tables": {name: len(rows) for name, rows in dataset.tables.items()},
            "sample_question": "What was net revenue in Q3 for enterprise customers?",
        }

    def _require_run(request: Request, run_id: str) -> dict[str, Any]:
        record = runs.get_run(run_id)
        if record is None:
            raise HTTPException(status_code=404, detail="run not found")
        _require_dataset(request, record["dataset"])
        return record

    @app.post("/api/runs", response_model=RunCreatedOut, responses=MUTATION_ERRORS)
    def create_run(
        request: RunRequest,
        http_request: Request,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        _require_dataset(http_request, request.dataset)
        if not warehouse.exists(request.dataset):
            raise HTTPException(
                status_code=404, detail=f"unknown dataset {request.dataset!r}"
            )
        if idempotency_key and len(idempotency_key) > 128:
            raise HTTPException(status_code=422, detail="Idempotency-Key is longer than 128")
        candidate = f"run_{uuid.uuid4().hex[:12]}"
        if idempotency_key:
            run_id = runs.claim_idempotency(idempotency_key, candidate)
            if run_id != candidate:
                if getattr(http_request.state, "scopes", None) is not None:
                    _require_run(http_request, run_id)
                return {"run_id": run_id, "status": "replayed", "replayed": True}
        else:
            run_id = candidate
        manager.submit(request, run_id=run_id, actor=getattr(http_request.state, "actor", ""))
        return {"run_id": run_id, "status": "started", "replayed": False}

    @app.get("/api/runs", response_model=list[RunRecordOut])
    def list_runs(
        request: Request,
        response: Response,
        limit: int = Query(default=20, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> list[dict[str, Any]]:
        if getattr(request.state, "scopes", None) is None:
            response.headers["X-Total-Count"] = str(runs.count_runs())
            return runs.list_runs(limit=limit, offset=offset)

        # Apply pagination to visible runs only, including the count header.
        page = []
        visible = 0
        for start in range(0, runs.count_runs(), 200):
            for record in runs.list_runs(limit=200, offset=start):
                if _allowed(request, record["dataset"]):
                    if offset <= visible < offset + limit:
                        page.append(record)
                    visible += 1
        response.headers["X-Total-Count"] = str(visible)
        return page

    @app.get("/api/runs/{run_id}", response_model=RunDetailOut, responses=NOT_FOUND)
    def get_run(run_id: str, request: Request) -> dict[str, Any]:
        record = _require_run(request, run_id)
        receipt = runs.get_receipt(run_id)
        history = events.read(run_id)

        def latest(event_type: str) -> dict[str, Any] | None:
            return next((e.payload for e in reversed(history) if e.type == event_type), None)

        # Include dataset_fallback from run config if present
        dataset_fallback = record.get("config", {}).get("dataset_fallback")
        base = {
            "run": record,
            "answer": receipt.answer.model_dump() if receipt else None,
            "receipt_hash": receipt.receipt_hash if receipt else None,
            "assurance": receipt.assurance if receipt else "",
            "model_mode": receipt.model_mode if receipt else "",
            "external_truth": receipt.effective_external_truth if receipt else False,
            "claims": runs.claims_for(run_id),
            "chain_valid": events.verify_chain(run_id),
            "parts": runs.parts_for(run_id),
            "ranking": latest("ranking.computed"),
            "comparison": latest("comparison.computed"),
            "series": latest("series.computed"),
            "escalation": latest("run.escalated"),
            "failure": latest("run.failed"),
        }
        if dataset_fallback is not None:
            base["dataset_fallback"] = dataset_fallback
        return base

    @app.get(
        "/api/runs/{run_id}/refusal",
        responses=NOT_FOUND | {409: {"model": ErrorOut, "description": "Run was not refused"}},
    )
    def get_refusal(run_id: str, request: Request) -> dict[str, Any]:
        """Signed record of a refused run (escalated, no published answer)."""
        record = _require_run(request, run_id)
        refusal = build_refusal(record, events.read(run_id), key=settings.receipt_key)
        if refusal is None:
            raise HTTPException(
                status_code=409,
                detail=f"run {run_id} was not refused (status {record.get('status')})",
            )
        return refusal.model_dump(mode="json")

    @app.post(
        "/api/runs/{run_id}/resume",
        response_model=ResumeOut,
        status_code=202,
        responses={
            **NOT_FOUND,
            409: {"model": ErrorOut, "description": "Run finished or already resuming"},
        },
    )
    def resume_run(run_id: str, request: Request) -> dict[str, Any]:
        record = _require_run(request, run_id)
        if record["status"] in TERMINAL:
            raise HTTPException(status_code=409, detail="run already finished")
        actor = getattr(request.state, "actor", "")
        queued = manager.submit_resume(run_id, actor) if actor else manager.submit_resume(run_id)
        if not queued:
            raise HTTPException(status_code=409, detail="run is already resuming")
        return {"run_id": run_id, "status": "resuming", "answer": None}

    stream_slots = threading.BoundedSemaphore(max(1, settings.max_streams))

    @app.get("/api/runs/{run_id}/events")
    def stream_events(run_id: str, request: Request) -> StreamingResponse:
        _require_run(request, run_id)
        if not stream_slots.acquire(blocking=False):
            raise HTTPException(status_code=429, detail="too many open event streams")

        def generate():
            try:
                seq = int(request.headers.get("last-event-id") or 0)
                version = events.version(run_id)
                while True:
                    batch = events.read(run_id, seq)
                    for event in batch:
                        seq = event.seq
                        yield (
                            f"id: {event.seq}\nevent: {event.type}\n"
                            f"data: {event.model_dump_json()}\n\n"
                        )
                    record = runs.get_run(run_id)
                    status = record["status"] if record else RunStatus.FAILED.value
                    if status in TERMINAL and not batch:
                        yield "event: stream.end\ndata: {}\n\n"
                        return
                    # Woken by the next append; the timeout covers another process.
                    version = events.wait_for_change(run_id, version, timeout=1.0)
            finally:
                stream_slots.release()

        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/runs/{run_id}/events.json", response_model=list[Event], responses=NOT_FOUND)
    def events_json(run_id: str, request: Request) -> list[dict[str, Any]]:
        _require_run(request, run_id)
        return [event.model_dump() for event in events.read(run_id)]

    @app.get("/api/runs/{run_id}/receipt", response_model=Receipt, responses=NOT_FOUND)
    def get_receipt(run_id: str, request: Request) -> dict[str, Any]:
        _require_run(request, run_id)
        receipt = runs.get_receipt(run_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="no receipt for this run")
        return receipt.model_dump()

    @app.get("/api/runs/{run_id}/training-example", responses=NOT_FOUND)
    def training_example(run_id: str, request: Request) -> dict[str, Any]:
        from ..training import dispute_example

        record = _require_run(request, run_id)
        row = dispute_example(run_id, record["question"], events.read(run_id))
        if row is None:
            raise HTTPException(status_code=404, detail="no adjudicated dispute in this run")
        return row

    def _verify_checks(
        receipt: Receipt, dataset: Dataset, log: EventStore | None = None
    ) -> list[Check]:
        sql_sandbox = None
        run_settings = settings
        if not settings.postgres_dsn and not settings.duckdb_path:
            run_settings = settings.ensure_duckdb(dataset)
        if run_settings.postgres_dsn:
            sql_sandbox = run_settings.postgres_backend()
        elif run_settings.duckdb_path:
            from ..duckdb_backend import DuckDBBackend

            sql_sandbox = DuckDBBackend(
                run_settings.duckdb_path,
                row_limit=run_settings.sql_row_limit,
                time_limit_s=run_settings.sql_time_limit_s,
            )
        try:
            from ..config import bundled_receipt_public_key

            runtime_config, runtime_oracle = _runtime_oracle()
            oracle_dataset = settings.load_oracle()
            oracle_db = settings.load_oracle_db()
            require_oracle = settings.require_oracle
            if runtime_config is not None:
                oracle_dataset = runtime_oracle
                oracle_db = None
                require_oracle = require_oracle or bool(runtime_config.get("required", True))
            return verify_receipt(
                receipt,
                dataset,
                key=settings.receipt_key or bundled_receipt_public_key(),
                sql_sandbox=sql_sandbox,
                events=log,
                approved_definitions=settings.approved_definition_set() or None,
                reconciliation=settings.reconciliation_totals() or None,
                oracle=oracle_dataset,
                oracle_db=oracle_db,
                require_oracle=require_oracle,
                # When the service holds a signing key, every receipt it verifies
                # must carry a valid signature; unsigned or re-sealed files fail.
                require_signature=bool(settings.receipt_key),
                tolerance=settings.tolerance_policy(),
            )
        finally:
            if sql_sandbox is not None:
                sql_sandbox.close()

    def _verification_result(
        checks: list[Check],
        prove_events: bool = False,
        external_truth: bool = False,
    ) -> dict[str, Any]:
        return {
            "ok": all(c.ok for c in checks),
            "checks": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks],
            "provenance_checked": prove_events,
            "external_truth": external_truth,
        }

    @app.post("/api/verify", response_model=VerifyBatchOut)
    def verify_portable(
        request: VerifyReceiptIn | VerifyBatchIn, http_request: Request
    ) -> dict[str, Any]:
        """Replay submitted receipts without consulting a stored run or event log."""
        receipts = [request.receipt] if isinstance(request, VerifyReceiptIn) else request.receipts
        datasets = {
            info.sha256: info.name for info in warehouse.list() if _allowed(http_request, info.name)
        }
        results = []
        for receipt in receipts:
            if not _allowed(http_request, receipt.dataset):
                detail = f"dataset {receipt.dataset!r} is outside this token's scope"
                checks = [Check("dataset.scope", False, detail)]
            else:
                try:
                    dataset = warehouse.get(datasets.get(receipt.dataset_sha256, receipt.dataset))
                except DatasetError as exc:
                    checks = [Check("dataset", False, str(exc))]
                else:
                    checks = _verify_checks(receipt, dataset)
            results.append({
                "receipt_hash": receipt.receipt_hash,
                "run_id": receipt.run_id,
                "assurance": receipt.assurance,
                "model_mode": receipt.model_mode,
                **_verification_result(
                    checks, external_truth=receipt.effective_external_truth
                ),
            })
        verified = sum(result["ok"] for result in results)
        return {
            "ok": verified == len(results), "count": len(results),
            "verified": verified, "receipts": results,
        }

    @app.post("/api/receipts/seal", response_model=SealReceiptOut)
    def seal_receipt(request: VerifyReceiptIn) -> dict[str, Any]:
        """Recompute a receipt's checksum (for tamper demos, not a signature).

        The seal is public checksum, not a secret; re-sealing lets the tamper lab
        show that even a valid seal fails when evidence no longer re-executes.
        """
        return {"receipt": request.receipt.sealed().model_dump(mode="json")}

    def _dataset_for_receipt(receipt: Receipt, dataset_name: str) -> Dataset:
        """The snapshot sealed by the receipt: current dataset if it matches, else snapshot."""
        from ..snapshots import load_snapshot

        try:
            dataset = warehouse.get(dataset_name)
        except DatasetError as exc:
            snapshot = load_snapshot(settings.workspace_data_dir, receipt.dataset_sha256)
            if snapshot is None:
                raise HTTPException(
                    status_code=409, detail=f"dataset for this run is unavailable: {exc}"
                ) from exc
            return snapshot
        if dataset.sha256() != receipt.dataset_sha256:
            snapshot = load_snapshot(settings.workspace_data_dir, receipt.dataset_sha256)
            if snapshot is not None:
                return snapshot
        return dataset

    @app.get("/api/runs/{run_id}/bundle", responses=NOT_FOUND)
    def download_bundle(run_id: str, request: Request) -> Response:
        """Self-contained zip: receipt, sealed dataset CSVs, contract (if any), README."""
        record = _require_run(request, run_id)
        receipt = runs.get_receipt(run_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="no receipt for this run")
        dataset = _dataset_for_receipt(receipt, record["dataset"])
        oracle = _dataset_by_sha(receipt.oracle_sha256) if receipt.oracle_sha256 else None
        try:
            payload = verification_bundle(receipt, dataset, oracle=oracle)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return Response(
            content=payload,
            media_type="application/zip",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="crosscheck-{run_id}.zip"'
                )
            },
        )

    @app.get("/api/runs/{run_id}/report", responses=NOT_FOUND)
    def audit_report(run_id: str, request: Request) -> HTMLResponse:
        """Human-readable audit report for a sealed receipt (same data as report.html)."""
        _require_run(request, run_id)
        receipt = runs.get_receipt(run_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="no receipt for this run")
        return HTMLResponse(
            render_report_html(receipt, verification_command(receipt)),
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/runs/{run_id}/verify", response_model=VerifyOut, responses=NOT_FOUND)
    def verify(run_id: str, request: Request) -> dict[str, Any]:
        record = _require_run(request, run_id)
        receipt = runs.get_receipt(run_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="no receipt for this run")
        dataset = _dataset_for_receipt(receipt, record["dataset"])
        checks = _verify_checks(receipt, dataset, events)
        # The receipt's event digest ties it to this run's log, not just to the data.
        expected = sha256_text(
            "".join(e.hash for e in substantive_events(events.read(run_id)))
        )
        checks.append(
            Check(
                "events_hash",
                expected == receipt.events_hash,
                f"expected {receipt.events_hash[:16]}..., got {expected[:16]}...",
            )
        )
        return _verification_result(
            checks,
            prove_events=True,
            external_truth=receipt.effective_external_truth,
        )

    if (web / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

    return app
