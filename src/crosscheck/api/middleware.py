"""Operational middleware: request identity, timing, security headers, rate limits.

These are the things that separate a demo from something you would run for a team:
every response is traceable, every mutation is bounded, and the service exports the
numbers you need to operate it.
"""

from __future__ import annotations

import hmac
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from ..config import TokenEntry
from ..logging import request_id_var

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; media-src 'self'; font-src 'self'; connect-src 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)

_RUN_ID = re.compile(r"/api/runs/run_[0-9a-f]+")
_DATASET = re.compile(r"/api/datasets/[^/]+")


def _route_group(path: str) -> str:
    path = _RUN_ID.sub("/api/runs/{run_id}", path)
    return _DATASET.sub("/api/datasets/{name}", path)


class Metrics:
    """In-process counters. DB-derived numbers are added by the API at render time."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: dict[tuple[str, str, int], int] = defaultdict(int)
        self._duration_ms: dict[tuple[str, str], float] = defaultdict(float)
        self._started = time.time()

    def observe(self, method: str, path: str, status: int, ms: float) -> None:
        group = _route_group(path)
        with self._lock:
            self._requests[(method, group, status)] += 1
            self._duration_ms[(method, group)] += ms

    @property
    def uptime_s(self) -> float:
        return round(time.time() - self._started, 1)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "uptime_s": self.uptime_s,
                "requests": [
                    {"method": m, "path": p, "status": s, "count": c}
                    for (m, p, s), c in sorted(self._requests.items())
                ],
                "duration_ms": [
                    {"method": m, "path": p, "total_ms": round(v, 1)}
                    for (m, p), v in sorted(self._duration_ms.items())
                ],
            }

    def prometheus(self) -> str:
        lines = [
            "# HELP crosscheck_up 1 when the service is serving",
            "# TYPE crosscheck_up gauge",
            "crosscheck_up 1",
            "# HELP crosscheck_uptime_seconds Seconds since process start",
            "# TYPE crosscheck_uptime_seconds gauge",
            f"crosscheck_uptime_seconds {self.uptime_s}",
            "# HELP crosscheck_http_requests_total HTTP requests by route",
            "# TYPE crosscheck_http_requests_total counter",
        ]
        with self._lock:
            for (method, path, status), count in sorted(self._requests.items()):
                lines.append(
                    f'crosscheck_http_requests_total{{method="{method}",'
                    f'path="{path}",status="{status}"}} {count}'
                )
            for (method, path), total in sorted(self._duration_ms.items()):
                lines.append(
                    f'crosscheck_http_request_duration_ms_sum{{method="{method}",'
                    f'path="{path}"}} {total:.1f}'
                )
        return "\n".join(lines) + "\n"


class RateLimiter:
    """A sliding window per client key with TTL eviction for idle keys."""

    def __init__(self, limit: int = 120, window_s: float = 60.0) -> None:
        self.limit = limit
        self.window_s = window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()

    def prune(self, now: float | None = None) -> None:
        """Drop keys whose last request was over 5 windows ago."""
        now = time.monotonic() if now is None else now
        ttl = self.window_s * 5
        for key, last in list(self._last.items()):
            if now - last > ttl:
                self._hits.pop(key, None)
                self._last.pop(key, None)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            self.prune(now)
            hits = self._hits[key]
            while hits and now - hits[0] > self.window_s:
                hits.popleft()
            self._last[key] = now
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True


def _permitted(role: str, method: str, path: str) -> bool:
    if role == "admin" or method == "GET":
        return True
    if method != "POST":
        return False
    if path == "/api/verify" or re.fullmatch(r"/api/runs/[^/]+/verify", path):
        return True
    return role == "analyst" and (
        path == "/api/runs" or re.fullmatch(r"/api/runs/[^/]+/resume", path) is not None
    )


class GovernanceMiddleware(BaseHTTPMiddleware):
    """Identity + headers + limits in one place.

    - adds X-Request-ID, timing headers and security headers to every response
    - rate-limits mutations (POST/DELETE) per client
    - optionally requires a bearer token for every /api route when
      CROSSCHECK_TOKENS or CROSSCHECK_API_TOKEN is set; health stays public, and the SSE
      stream may take ?token= because EventSource cannot set headers
    """

    PUBLIC_API = frozenset({"/api/health"})

    def __init__(
        self,
        app: Any,
        metrics: Metrics,
        limiter: RateLimiter,
        api_token: str = "",
        read_token: str = "",
        allow_local_datasets: bool = False,
        trust_proxy: bool = False,
        tokens: list[TokenEntry] | None = None,
    ) -> None:
        super().__init__(app)
        self.metrics = metrics
        self.limiter = limiter
        self.api_token = api_token
        self.read_token = read_token
        self.tokens = tokens or []
        self.allow_local_datasets = allow_local_datasets
        self.trust_proxy = trust_proxy

    def _client_key(self, request: Request) -> str:
        """Trust X-Forwarded-For only when explicitly enabled behind a real proxy."""
        if self.trust_proxy:
            forwarded = request.headers.get("x-forwarded-for", "")
            if forwarded:
                return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        started = time.perf_counter()
        path = request.url.path
        method = request.method
        token = request_id_var.set(request_id)
        try:
            if path.startswith("/api/") and path not in self.PUBLIC_API and self.tokens:
                scheme, _, value = request.headers.get("authorization", "").partition(" ")
                supplied = value.strip() if scheme.lower() == "bearer" else ""
                if not supplied and re.fullmatch(r"/api/runs/[^/]+/events", path):
                    supplied = request.query_params.get("token", "")
                candidate = supplied.encode()
                identity = None
                for label, role, secret, scopes in self.tokens:
                    if hmac.compare_digest(candidate, secret.encode()):
                        identity = (label, role, scopes)
                if identity is None:
                    return self._finish(
                        JSONResponse({"detail": "unauthorized"}, status_code=401),
                        request_id, started, method, path,
                    )
                request.state.actor, request.state.role, request.state.scopes = identity
                detail = ""
                if request.state.scopes is not None and path.startswith("/api/datasets") and (
                    method in {"POST", "DELETE"}
                ):
                    action = "create" if method == "POST" else "delete"
                    detail = f"scoped token cannot {action} datasets"
                elif not _permitted(request.state.role, method, path):
                    detail = f"role '{request.state.role}' may not {method} {path}"
                if detail:
                    return self._finish(
                        JSONResponse({"detail": detail}, status_code=403),
                        request_id, started, method, path,
                    )
            elif path.startswith("/api/") and path not in self.PUBLIC_API and self.api_token:
                header = request.headers.get("authorization", "")
                supplied = header.removeprefix("Bearer ").strip()
                if not supplied and path.startswith("/api/runs/") and path.endswith("/events"):
                    supplied = request.query_params.get("token", "")
                if hmac.compare_digest(supplied, self.api_token):
                    request.state.role = "admin"
                elif self.read_token and hmac.compare_digest(supplied, self.read_token):
                    # A read-only role may read runs/receipts and verify receipts,
                    # but cannot start runs, resume, or mutate datasets.
                    read_only_ok = _permitted("reader", method, path)
                    if not read_only_ok:
                        return self._finish(
                            JSONResponse({"detail": "read-only token"}, status_code=403),
                            request_id,
                            started,
                            method,
                            path,
                        )
                    request.state.role = "reader"
                else:
                    return self._finish(
                        JSONResponse({"detail": "unauthorized"}, status_code=401),
                        request_id,
                        started,
                        method,
                        path,
                    )
            if (
                (
                    path.startswith("/api/datasets")
                    or path.startswith("/api/metrics/contracts")
                    or path.startswith("/api/reconciliation")
                )
                and method in {"POST", "PUT", "PATCH", "DELETE"}
                and not self.api_token
                and not self.tokens
                and not self.allow_local_datasets
            ):
                return self._finish(
                    JSONResponse(
                        {
                            "detail": (
                                "dataset and metric-contract changes need "
                                "CROSSCHECK_API_TOKEN (or "
                                "CROSSCHECK_ALLOW_LOCAL_DATASETS=1 on a trusted local "
                                "deployment)"
                            )
                        },
                        status_code=403,
                    ),
                    request_id,
                    started,
                    method,
                    path,
                )
            if (
                path.startswith("/api/")
                and method in {"POST", "PUT", "PATCH", "DELETE"}
                and not self.limiter.allow(self._client_key(request))
            ):
                return self._finish(
                    JSONResponse(
                        {"detail": "rate limit exceeded"},
                        status_code=429,
                        headers={"Retry-After": "30"},
                    ),
                    request_id,
                    started,
                    method,
                    path,
                )

            response = await call_next(request)
            return self._finish(response, request_id, started, method, path)
        finally:
            request_id_var.reset(token)

    def _finish(
        self, response: Response, request_id: str, started: float, method: str, path: str
    ) -> Response:
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-ms"] = f"{elapsed_ms:.1f}"
        response.headers["Server-Timing"] = f"app;dur={elapsed_ms:.1f}"
        response.headers.setdefault("Content-Security-Policy", CSP)
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        self.metrics.observe(method, path, response.status_code, elapsed_ms)
        return response
