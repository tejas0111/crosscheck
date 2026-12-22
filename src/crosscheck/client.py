"""A small synchronous client for the Crosscheck HTTP API.

    from crosscheck.client import Client
    with Client("http://localhost:8000") as cc:
        result = cc.ask("What was net revenue in Q3 for enterprise customers?")
        print(result.answer["display"])   # $97,653.58
        print(cc.verify(result.run_id)["ok"])

Every method raises `CrosscheckError` with the server's detail on a non-2xx response.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx

TERMINAL = {"COMPLETED", "ESCALATED", "FAILED"}


class CrosscheckError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class RunResult:
    run_id: str
    status: str
    answer: dict[str, Any] | None
    receipt_hash: str | None
    claims: list[dict[str, Any]]

    @property
    def verified(self) -> bool:
        return bool(self.answer and self.answer.get("confidence") == "verified")

    @classmethod
    def from_api(cls, body: dict[str, Any]) -> RunResult:
        return cls(
            run_id=body["run"]["id"],
            status=body["run"]["status"],
            answer=body.get("answer"),
            receipt_hash=body.get("receipt_hash"),
            claims=body.get("claims", []),
        )


class Client:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        token: str | None = None,
        timeout: float = 30.0,
        http: httpx.Client | None = None,
    ) -> None:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self._http = http or httpx.Client(
            base_url=base_url.rstrip("/"), timeout=timeout, headers=headers
        )
        self._owns_http = http is None

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def _json(self, response: httpx.Response) -> Any:
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail")
            except Exception:  # noqa: BLE001 - non-JSON error body
                detail = response.text[:200]
            raise CrosscheckError(f"HTTP {response.status_code}: {detail}", response.status_code)
        return response.json()

    # -- reads -----------------------------------------------------------------
    def health(self) -> dict[str, Any]:
        return self._json(self._http.get("/api/health"))

    def datasets(self) -> list[dict[str, Any]]:
        return self._json(self._http.get("/api/datasets"))

    def stats(self) -> dict[str, Any]:
        return self._json(self._http.get("/api/stats"))

    def runs(self, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
        return self._json(self._http.get("/api/runs", params={"limit": limit, "offset": offset}))

    def get_run(self, run_id: str) -> RunResult:
        return RunResult.from_api(self._json(self._http.get(f"/api/runs/{run_id}")))

    def receipt(self, run_id: str) -> dict[str, Any]:
        return self._json(self._http.get(f"/api/runs/{run_id}/receipt"))

    def verify(self, run_id: str) -> dict[str, Any]:
        return self._json(self._http.post(f"/api/runs/{run_id}/verify"))

    # -- writes ----------------------------------------------------------------
    def upload_dataset(self, name: str, files: dict[str, bytes]) -> dict[str, Any]:
        multipart = [
            ("files", (filename, content, "text/csv"))
            for filename, content in files.items()
        ]
        return self._json(
            self._http.post("/api/datasets", data={"name": name}, files=multipart)
        )

    def delete_dataset(self, name: str) -> None:
        self._json(self._http.delete(f"/api/datasets/{name}"))

    def create_run(
        self,
        question: str,
        dataset: str = "demo",
        pace_ms: int = 0,
        idempotency_key: str | None = None,
    ) -> str:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
        body = self._json(
            self._http.post(
                "/api/runs",
                json={"question": question, "dataset": dataset, "pace_ms": pace_ms},
                headers=headers,
            )
        )
        return str(body["run_id"])

    def wait(self, run_id: str, timeout: float = 30.0, poll: float = 0.1) -> RunResult:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = self.get_run(run_id)
            if result.status in TERMINAL:
                return result
            time.sleep(poll)
        raise CrosscheckError(f"run {run_id} did not finish within {timeout}s")

    def ask(
        self, question: str, dataset: str = "demo", timeout: float = 30.0
    ) -> RunResult:
        return self.wait(self.create_run(question, dataset), timeout=timeout)

    def resume(self, run_id: str, timeout: float = 30.0) -> RunResult:
        """Request a resume (202) and wait for the run to finish.

        Resuming a finished run is a no-op: its result is returned instead of a 409.
        """
        current = self.get_run(run_id)
        if current.status in TERMINAL:
            return current
        self._json(self._http.post(f"/api/runs/{run_id}/resume"))
        return self.wait(run_id, timeout=timeout)
