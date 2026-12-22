"""HTTP API: run management, live event stream, receipt verification."""

from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config import Settings
from ..dataset import Dataset, demo_dataset
from ..events import EventStore
from ..models import RunStatus
from ..orchestrator import Orchestrator, RunOutcome
from ..receipts import verify_receipt
from ..store import RunStore

TERMINAL = {
    RunStatus.COMPLETED.value,
    RunStatus.ESCALATED.value,
    RunStatus.FAILED.value,
}


class RunRequest(BaseModel):
    question: str = Field(min_length=8, max_length=500)
    pace_ms: int = Field(default=0, ge=0, le=2000)


class RunManager:
    """Runs the orchestrator off the request thread so SSE can stream it live."""

    def __init__(self, orchestrator: Orchestrator, dataset: Dataset) -> None:
        self.orchestrator = orchestrator
        self.dataset = dataset
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="crosscheck-run")

    def submit(self, question: str, pace_ms: int) -> str:
        run_id = f"run_{uuid.uuid4().hex[:12]}"
        self.pool.submit(self._execute, run_id, question, pace_ms)
        # The worker creates the record; wait briefly so the client can subscribe.
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if self.orchestrator.runs.get_run(run_id) is not None:
                break
            time.sleep(0.01)
        return run_id

    def _execute(self, run_id: str, question: str, pace_ms: int) -> RunOutcome | None:
        try:
            return self.orchestrator.start(
                question, self.dataset, pace_ms=pace_ms, run_id=run_id
            )
        except Exception:  # noqa: BLE001 - already recorded as run.failed events
            return None

    def shutdown(self) -> None:
        self.pool.shutdown(wait=True)


def load_dataset(settings: Settings) -> Dataset:
    path = Path(settings.dataset_path)
    if path.is_dir() and any(path.glob("*.csv")):
        return Dataset.load_csvs(path)
    if path.is_file():
        return Dataset.load_csvs(path.parent, name=path.stem)
    return demo_dataset()


def create_app(
    settings: Settings | None = None,
    events: EventStore | None = None,
    runs: RunStore | None = None,
    dataset: Dataset | None = None,
) -> FastAPI:
    settings = settings or Settings()
    events = events or EventStore(settings.db_path)
    runs = runs or RunStore(settings.db_path)
    dataset = dataset or load_dataset(settings)
    orchestrator = Orchestrator(settings, events, runs)
    manager = RunManager(orchestrator, dataset)

    app = FastAPI(
        title="Crosscheck",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.events = events
    app.state.runs = runs
    app.state.orchestrator = orchestrator
    app.state.manager = manager
    app.state.dataset = dataset

    web = Path(settings.web_dir)

    # -- pages -----------------------------------------------------------------
    @app.get("/", include_in_schema=False)
    def landing() -> FileResponse:
        return FileResponse(web / "index.html")

    @app.get("/console", include_in_schema=False)
    def console() -> FileResponse:
        return FileResponse(web / "console.html")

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

    # -- api -------------------------------------------------------------------
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "dataset": dataset.name,
            "dataset_sha256": dataset.sha256(),
            "model": "online" if settings.online_model else "offline-policy",
        }

    @app.get("/api/demo/dataset")
    def demo_dataset_info() -> dict[str, Any]:
        return {
            "name": dataset.name,
            "sha256": dataset.sha256(),
            "tables": {name: len(rows) for name, rows in dataset.tables.items()},
            "sample_question": "What was net revenue in Q3 for enterprise customers?",
        }

    @app.post("/api/runs")
    def create_run(request: RunRequest) -> dict[str, str]:
        run_id = manager.submit(request.question, request.pace_ms)
        return {"run_id": run_id, "status": "started"}

    @app.get("/api/runs")
    def list_runs() -> list[dict[str, Any]]:
        return runs.list_runs()

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, Any]:
        record = runs.get_run(run_id)
        if record is None:
            raise HTTPException(status_code=404, detail="run not found")
        receipt = runs.get_receipt(run_id)
        return {
            "run": record,
            "answer": receipt.answer.model_dump() if receipt else None,
            "receipt_hash": receipt.receipt_hash if receipt else None,
            "claims": runs.claims_for(run_id),
        }

    @app.get("/api/runs/{run_id}/events")
    def stream_events(run_id: str, request: Request) -> StreamingResponse:
        if runs.get_run(run_id) is None:
            raise HTTPException(status_code=404, detail="run not found")

        def generate():
            seq = int(request.headers.get("last-event-id") or 0)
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
                time.sleep(0.05)

        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/runs/{run_id}/events.json")
    def events_json(run_id: str) -> list[dict[str, Any]]:
        if runs.get_run(run_id) is None:
            raise HTTPException(status_code=404, detail="run not found")
        return [event.model_dump() for event in events.read(run_id)]

    @app.get("/api/runs/{run_id}/receipt")
    def get_receipt(run_id: str) -> dict[str, Any]:
        receipt = runs.get_receipt(run_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="no receipt for this run")
        return receipt.model_dump()

    @app.get("/api/runs/{run_id}/training-example")
    def training_example(run_id: str) -> dict[str, Any]:
        from ..training import dispute_example

        record = runs.get_run(run_id)
        if record is None:
            raise HTTPException(status_code=404, detail="run not found")
        row = dispute_example(run_id, record["question"], events.read(run_id))
        if row is None:
            raise HTTPException(status_code=404, detail="no adjudicated dispute in this run")
        return row

    @app.post("/api/runs/{run_id}/verify")
    def verify(run_id: str) -> dict[str, Any]:
        receipt = runs.get_receipt(run_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="no receipt for this run")
        checks = verify_receipt(receipt, dataset)
        return {
            "ok": all(c.ok for c in checks),
            "checks": [
                {"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks
            ],
        }

    if (web / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

    return app
