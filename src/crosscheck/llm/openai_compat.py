"""OpenAI-compatible chat-completions gateway.

Works with any provider that speaks the same shape (OpenAI, Azure-compatible
gateways, vLLM, llama.cpp server, and Adaption Labs-style infrastructure when it
exposes an OpenAI-compatible endpoint). No SDK dependency, no key ever logged.
"""

from __future__ import annotations

import time

import httpx

from .base import ModelError, ModelResponse

RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}


class OpenAICompatGateway:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_s: float = 30.0,
        temperature: float = 0.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self.temperature = temperature
        self.name = f"openai-compat:{model}"

    def _post(self, payload: dict[str, object]) -> httpx.Response:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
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

    def complete(self, system: str, user: str) -> ModelResponse:
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {"type": "json_object"},
        }
        try:
            response = retry_call(lambda: self._post(payload), attempts=3, base_delay=0.4)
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
