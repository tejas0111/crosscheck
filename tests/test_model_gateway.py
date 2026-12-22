"""The OpenAI-compatible gateway: payload, parsing, retries and failure mapping.

This is the code that would talk to a real provider, so its error behaviour is
tested without a network: a fake `httpx.post` returns canned responses.
"""

from __future__ import annotations

import httpx
import pytest

from crosscheck.llm import openai_compat
from crosscheck.llm.base import ModelError


class FakeResponse:
    def __init__(self, status: int, body: dict) -> None:
        self.status_code = status
        self._body = body
        self.request = httpx.Request("POST", "http://model.test/v1/chat/completions")

    def json(self) -> dict:
        return self._body

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=self.request, response=self)  # type: ignore[arg-type]


def gateway() -> openai_compat.OpenAICompatGateway:
    return openai_compat.OpenAICompatGateway("http://model.test/v1/", "test-key", "m-1")


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(openai_compat.time, "sleep", lambda _seconds: None)


def test_complete_sends_the_right_request_and_parses_the_reply(monkeypatch):
    seen: dict = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, json=json, headers=headers, timeout=timeout)
        return FakeResponse(
            200,
            {
                "model": "m-1",
                "choices": [{"message": {"content": '{"ok": true}'}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7},
            },
        )

    monkeypatch.setattr(openai_compat.httpx, "post", fake_post)
    response = gateway().complete("be terse", "what is 2+2?")

    assert response.text == '{"ok": true}'
    assert response.total_tokens == 18
    assert seen["url"] == "http://model.test/v1/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer test-key"
    assert seen["json"]["messages"] == [
        {"role": "system", "content": "be terse"},
        {"role": "user", "content": "what is 2+2?"},
    ]
    assert seen["json"]["response_format"] == {"type": "json_object"}


def test_no_authorization_header_without_a_key(monkeypatch):
    seen: dict = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(headers=headers)
        return FakeResponse(200, {"choices": [{"message": {"content": "{}"}}]})

    monkeypatch.setattr(openai_compat.httpx, "post", fake_post)
    openai_compat.OpenAICompatGateway("http://model.test/v1", "", "m").complete("s", "u")
    assert "Authorization" not in seen["headers"]


def test_retries_a_503_then_succeeds(monkeypatch):
    replies = [
        FakeResponse(503, {}),
        FakeResponse(200, {"choices": [{"message": {"content": "second time"}}]}),
    ]
    monkeypatch.setattr(openai_compat.httpx, "post", lambda *a, **k: replies.pop(0))
    assert gateway().complete("s", "u").text == "second time"


def test_gives_up_after_three_server_errors(monkeypatch):
    monkeypatch.setattr(openai_compat.httpx, "post", lambda *a, **k: FakeResponse(500, {}))
    with pytest.raises(ModelError):
        gateway().complete("s", "u")


def test_a_transport_error_becomes_a_model_error(monkeypatch):
    def boom(*args, **kwargs):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(openai_compat.httpx, "post", boom)
    with pytest.raises(ModelError, match="model request failed"):
        gateway().complete("s", "u")


def test_a_malformed_body_becomes_a_model_error(monkeypatch):
    monkeypatch.setattr(openai_compat.httpx, "post", lambda *a, **k: FakeResponse(200, {"nope": 1}))
    with pytest.raises(ModelError, match="malformed"):
        gateway().complete("s", "u")


def test_empty_content_is_returned_as_empty_text(monkeypatch):
    monkeypatch.setattr(
        openai_compat.httpx,
        "post",
        lambda *a, **k: FakeResponse(200, {"choices": [{"message": {"content": None}}]}),
    )
    assert gateway().complete("s", "u").text == ""
