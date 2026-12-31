"""OpenAI-compatible chat-completions / Responses gateway.

Works with any provider that speaks the same shape (OpenAI, Azure-compatible
gateways, vLLM, llama.cpp server, and Adaption Labs-style infrastructure when it
exposes an OpenAI-compatible endpoint). No SDK dependency, no key ever logged.

Two modes:
  - "chat" (default): POST /chat/completions  (original behaviour, unchanged).
  - "responses": POST /responses with SSE streaming, Codex UA/originator headers.
"""

from __future__ import annotations

import json
import re
import time

import httpx

from .base import ModelError, ModelResponse

RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}

# ── Responses API helpers ────────────────────────────────────────────────

_RESPONSES_SSE_PATTERN = re.compile(r"^data: (.*)$")


def _parse_sse_stream(response: httpx.Response):
    """Yield accumulated text deltas and the final ``usage`` / ``response`` from an SSE stream.

    Returns a list of (delta_text, accumulated_text) tuples, the final text,
    and a dict of {input_tokens, output_tokens} or None.
    """
    accumulated = ""
    events: list[tuple[str, str]] = []  # (event_name, json_payload)
    usage = None

    for line in response.iter_lines():
        if line.startswith("data: "):
            payload_text = line[6:]
            try:
                payload = json.loads(payload_text)
            except json.JSONDecodeError:
                continue
            # SSE may send raw event names or wrapped JSON; normalize:
            event_name = payload.get("event", "")
            data_val = payload.get("data", payload)
            if isinstance(data_val, str):
                try:
                    data_val = json.loads(data_val)
                except json.JSONDecodeError:
                    pass
            events.append((event_name, data_val))

    # Now process events in order
    for event_name, data in events:
        if event_name == "response.completed":
            # usage and final output
            comp = data.get("response", {}) or {}
            usage = comp.get("usage", {}) or {}
            output = comp.get("output", [])
            for item in (output or []):
                content = item.get("content", [])
                for txt in (content or []):
                    if isinstance(txt, str):
                        accumulated = txt
                    elif isinstance(txt, dict) and txt.get("text"):
                        accumulated = txt["text"]
        elif event_name == "response.output_text.done":
            accumulated = data.get("text", accumulated) or accumulated
        elif event_name == "response.output_text.delta":
            delta = data.get("text", "") or ""
            accumulated = (accumulated + delta) if accumulated else delta
        elif event_name == "response.output_text":
            # some providers emit this instead of delta/done
            txt = data.get("text", "") or ""
            accumulated = txt or accumulated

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
                lambda: self._chat_post(payload), attempts=3, base_delay=0.4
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
        try:
            response = retry_call(
                lambda: self._responses_post(payload), attempts=3, base_delay=0.4
            )
        except httpx.HTTPError as exc:
            raise ModelError(f"model request failed: {type(exc).__name__}") from exc

        # Parse SSE robustly
        accumulated, usage = _parse_sse_stream(response)

        # Fallback: try JSON body if usage is missing, regardless of whether
        # we already have accumulated text from SSE events.
        if not usage:
            try:
                body = response.json()
            except Exception:
                body = {}
            # response.completed path
            comp = body.get("response", {}) or {}
            comp_usage = comp.get("usage", {}) or {}
            comp_output = comp.get("output", [])
            texts: list[str] = []
            for item in (comp_output or []):
                content = item.get("content", [])
                for txt in (content or []):
                    if isinstance(txt, str):
                        texts.append(txt)
                    elif isinstance(txt, dict) and txt.get("text"):
                        texts.append(txt["text"])
            if texts:
                accumulated = texts[0]
            # Also try top-level output_text.done / delta
            if not accumulated:
                accumulated = body.get("output_text", {}).get("done", {}).get(
                    "text", ""
                ) or body.get("output_text", {}).get("delta", {}).get("text", "") or ""
            if comp_usage:
                usage = comp_usage

        return ModelResponse(
            text=accumulated or "",
            model=self.model,
            prompt_tokens=int(usage.get("input_tokens", 0)) if usage else 0,
            completion_tokens=int(usage.get("output_tokens", 0)) if usage else 0,
        )

    def _responses_post(self, payload: dict[str, object]) -> httpx.Response:
        headers = self._responses_headers()
        response = httpx.post(
            f"{self.base_url}/responses",
            json=payload,
            headers=headers,
            timeout=self.timeout_s,
            follow_redirects=True,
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


def retry_call(fn, attempts: int = 3, base_delay: float = 0.4):
    """Retry on retryable transport errors with exponential backoff + jitter."""
    import random

    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return fn()
        except httpx.HTTPStatusError as exc:
            last = exc
            if exc.response.status_code not in RETRY_STATUS or attempt == attempts - 1:
                raise
        except httpx.TransportError as exc:
            last = exc
            if attempt == attempts - 1:
                raise
        time.sleep(base_delay * (2**attempt) + random.random() * 0.1)
    raise ModelError("retries exhausted") from last
