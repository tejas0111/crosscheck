"""OpenAI-compatible chat-completions / Responses gateway.

Works with any provider that speaks the same shape (OpenAI, Azure-compatible
gateways, vLLM, llama.cpp server, and Adaption Labs-style infrastructure when it
exposes an OpenAI-compatible endpoint). No SDK dependency, no key ever logged.

Two modes:
  - "chat" (default): POST /chat/completions  (original behaviour, unchanged).
  - "responses": POST /responses with SSE streaming, Codex UA/originator headers.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import time

import httpx

from .base import ModelError, ModelResponse

RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}
RETRY_400_UPSTREAM_ERROR = {400}  # 400 with upstream_error also retryable

# Configurable retry count for the Responses gateway (POST+SSE parse).
CROSSCHECK_MODEL_RETRIES = int(
    os.environ.get("CROSSCHECK_MODEL_RETRIES", "5")
)

# ── Responses API helpers ────────────────────────────────────────────────

_RESPONSES_SSE_PATTERN = re.compile(r"^data: (.*)$")


def _parse_sse_stream(response: httpx.Response):
    """Yield accumulated text deltas and the final ``usage`` / ``response`` from an SSE stream.

    Xingchi Responses API sends separate ``event:`` header lines and payload ``type`` fields.
    We track the most recent event name from payload.type as fallback, and handle:
      - response.output_text.delta   → payload["delta"] (not "text")
      - response.output_text.done    → payload["text"]
      - response.output_text         → payload["text"] (some providers)
      - response.completed           → final output text + usage {input_tokens, output_tokens}
      - response.failed / error      → raise ModelError
      - metadata / ping                → ignore
    Prefer final done/completed text if non-empty, otherwise joined deltas.
    """
    accumulated = ""
    usage = None
    last_event: str | None = None  # track payload.type when event: header absent

    for line in response.iter_lines():
        if line.startswith("event: "):
            last_event = line[len("event: "):]
            continue
        if line.startswith("data: "):
            payload_text = line[6:]
            try:
                payload = json.loads(payload_text)
            except json.JSONDecodeError:
                continue
            # Normalise: some providers wrap in {"event": "...", "data": {...}};
            # others send raw JSON or use "type" instead of "event".
            event_name = payload.get("event") or payload.get("type") or last_event or ""
            data_val = payload.get("data", payload)
            if isinstance(data_val, str):
                with contextlib.suppress(json.JSONDecodeError):
                    data_val = json.loads(data_val)
            # If data_val is still not a dict, skip
            if not isinstance(data_val, dict):
                last_event = event_name
                continue

            ev = event_name.strip().lower()
            # Track usage/completed/failed from the final completed event
            if ev == "response.completed":
                comp = data_val.get("response", {}) or {}
                usage = comp.get("usage", {}) or {}
                output = comp.get("output", [])
                # If there's no output text, raise ModelError
                has_text = False
                for item in (output or []):
                    content = item.get("content", [])
                    for txt in (content or []):
                        if isinstance(txt, str) and txt or (
                            isinstance(txt, dict) and txt.get("text")
                        ):
                            has_text = True
                if not has_text:
                    raise ModelError("model returned no text output")
                for item in (output or []):
                    content = item.get("content", [])
                    for txt in (content or []):
                        if isinstance(txt, str):
                            accumulated = txt
                        elif isinstance(txt, dict) and txt.get("text"):
                            accumulated = txt["text"]
                last_event = ev
                continue
            if ev in ("response.failed", "response.error"):
                raise ModelError("model request failed on server")
            # Delta events: text is in payload["delta"], not "text"
            if ev == "response.output_text.delta":
                delta = data_val.get("delta", "") or ""
                accumulated = (accumulated + delta) if accumulated else delta
                last_event = ev
                continue
            # done event: text field
            if ev == "response.output_text.done":
                txt = data_val.get("text", "") or ""
                if txt:
                    accumulated = txt
                last_event = ev
                continue
            # fallback output_text event
            if ev == "response.output_text":
                txt = data_val.get("text", "") or ""
                accumulated = txt or accumulated
                last_event = ev
                continue
            # ignore metadata/ping/other
            last_event = ev

    # If we never saw completed but have deltas-only, that's fine — accumulated
    # already reflects joined deltas. If usage is still missing, try the raw
    # JSON body as a fallback (kept from original code).
    if not usage:
        try:
            body = response.json()
        except Exception:
            body = {}
        comp = body.get("response", {}) or {}
        comp_usage = comp.get("usage", {}) or {}
        if comp_usage:
            usage = comp_usage

    return accumulated, usage


class OpenAICompatGateway:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_s: float = 30.0,
        temperature: float = 0.0,
        model_api: str = "chat",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self.temperature = temperature
        self.model_api = model_api  # "chat" or "responses"
        self.name = f"openai-compat:{model}"

    def _chat_payload(self, system: str, user: str) -> dict[str, object]:
        return {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {"type": "json_object"},
        }

    def _responses_payload(self, system: str, user: str) -> dict[str, object]:
        return {
            "model": self.model,
            "input": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": True,
            "temperature": self.temperature,
        }

    def _chat_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _responses_headers(self) -> dict[str, str]:
        # Codex‑style headers required by Xingchi; omit and get 403 client_not_allowed
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "codex_cli_rs/0.200.0",
            "originator": "codex_cli_rs",
            "Accept": "text/event-stream",
        }
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _chat_complete(self, system: str, user: str) -> ModelResponse:
        payload = self._chat_payload(system, user)
        try:
            response = retry_call(
                lambda: self._chat_post(payload), attempts=5, base_delay=0.5
            )
        except httpx.HTTPError as exc:
            raise ModelError(f"model request failed: {type(exc).__name__}") from exc

        body = response.json()
        try:
            text = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise ModelError("malformed model response") from exc
        usage = body.get("usage") or {}
        return ModelResponse(
            text=text or "",
            model=str(body.get("model", self.model)),
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
        )

    def _chat_post(self, payload: dict[str, object]) -> httpx.Response:
        headers = self._chat_headers()
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            headers=headers,
            timeout=self.timeout_s,
        )
        if response.status_code in RETRY_STATUS:
            raise httpx.HTTPStatusError(
                f"retryable {response.status_code}", request=response.request, response=response
            )
        response.raise_for_status()
        return response

    def _responses_complete(self, system: str, user: str) -> ModelResponse:
        payload = self._responses_payload(system, user)

        def _attempt() -> ModelResponse:
            response = self._responses_post(payload)
            # Parse SSE robustly; parser includes JSON-body fallback if usage is missing.
            accumulated, usage = _parse_sse_stream(response)
            if not accumulated.strip():
                raise ModelError("model returned no text")
            return ModelResponse(
                text=accumulated,
                model=self.model,
                prompt_tokens=int(usage.get("input_tokens", 0)) if usage else 0,
                completion_tokens=int(usage.get("output_tokens", 0)) if usage else 0,
            )

        try:
            return retry_call(_attempt, attempts=CROSSCHECK_MODEL_RETRIES, base_delay=0.4)
        except (httpx.HTTPError, ModelError) as exc:
            raise ModelError(f"model request failed: {type(exc).__name__}") from exc

    def _extract_upstream_error(self, response: httpx.Response) -> str | None:
        """Check if a 400 response from Xingchi contains upstream_error."""
        if response.status_code != 400:
            return None
        try:
            body = response.json()
        except Exception:
            return None
        text = json.dumps(body)
        if "upstream_error" in text:
            return "upstream_error"
        return None

    def _responses_post(self, payload: dict[str, object]) -> httpx.Response:
        headers = self._responses_headers()
        response = httpx.post(
            f"{self.base_url}/responses",
            json=payload,
            headers=headers,
            timeout=self.timeout_s,
            follow_redirects=True,
        )
        # 400 with upstream_error from Xingchi is retryable
        if response.status_code == 400:
            upstream = self._extract_upstream_error(response)
            if upstream:
                raise httpx.HTTPStatusError(
                    "retryable upstream_error", request=response.request, response=response
                )
        if response.status_code in RETRY_STATUS:
            raise httpx.HTTPStatusError(
                f"retryable {response.status_code}", request=response.request, response=response
            )
        response.raise_for_status()
        return response

    def complete(self, system: str, user: str) -> ModelResponse:
        if self.model_api == "responses":
            return self._responses_complete(system, user)
        return self._chat_complete(system, user)


def retry_call(fn, attempts: int = 5, base_delay: float = 0.5):
    """Retry on retryable transport errors with exponential backoff + jitter.

    Covers: transport/timeout errors, HTTP 408/409/425/429/5xx, 400 with
    upstream_error (Xingchi), and SSE parse/empty/failed events. Does NOT retry
    valid UnsupportedQuestion — that is a semantic refusal, not model failure.
    Total wait capped at ~15s; respects Retry-After if present.
    """
    import random

    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return fn()
        except httpx.HTTPStatusError as exc:
            last = exc
            status = exc.response.status_code
            # Respect Retry-After header if present
            retry_after = exc.response.headers.get("Retry-After")
            if retry_after:
                try:
                    wait_s = float(retry_after)
                except ValueError:
                    wait_s = int(retry_after)
                # Cap the wait to reasonable range
                wait_s = max(0.5, min(wait_s, 5))
            elif status in RETRY_STATUS or status in RETRY_400_UPSTREAM_ERROR:
                # Exponential backoff + jitter: 0.5 * 2^attempt + jitter
                wait_s = base_delay * (2 ** attempt) + random.random() * 0.1
                # Cap total wait: after 5 attempts ~0.5*(1+2+4+8+16) = 15.5s max
                wait_s = min(wait_s, 5.0)
            else:
                # Non-retryable status (401/403/404): raise immediately
                raise
            if attempt < attempts - 1:
                time.sleep(wait_s)
        except httpx.TimeoutException as exc:
            last = exc
            if attempt == attempts - 1:
                raise
            # Transport/timeout: exponential backoff + jitter
            wait_s = base_delay * (2 ** attempt) + random.random() * 0.1
            wait_s = min(wait_s, 5.0)
            if attempt < attempts - 1:
                time.sleep(wait_s)
        except httpx.ConnectError as exc:
            last = exc
            if attempt == attempts - 1:
                raise
            wait_s = base_delay * (2 ** attempt) + random.random() * 0.1
            wait_s = min(wait_s, 5.0)
            if attempt < attempts - 1:
                time.sleep(wait_s)
        except Exception as exc:
            last = exc
            if attempt == attempts - 1:
                raise
            wait_s = base_delay * (2 ** attempt) + random.random() * 0.1
            wait_s = min(wait_s, 5.0)
            if attempt < attempts - 1:
                time.sleep(wait_s)
    raise ModelError("retries exhausted") from last
