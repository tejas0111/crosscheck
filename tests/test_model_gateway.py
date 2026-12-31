"""The OpenAI-compatible gateway: payload, parsing, retries and failure mapping.

This is the code that would talk to a real provider, so its error behaviour is
tested without a network: a fake `httpx.post` returns canned responses.
"""

from __future__ import annotations

import json

import httpx
import pytest

from crosscheck.llm import openai_compat
from crosscheck.llm.base import ModelError


class FakeResponse:
    def __init__(self, status: int, body: str | dict) -> None:
        self.status_code = status
        if isinstance(body, dict):
            self._body = body
            self._json = body
        else:
            self._json = json.loads(body) if body else {}
            self._body = {"text": body} if body else {}
        self.request = httpx.Request("POST", "http://model.test/v1/chat/completions")

    def json(self) -> dict:
        return self._json

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=self.request, response=self)  # type: ignore[arg-type]


def gateway() -> openai_compat.OpenAICompatGateway:
    return openai_compat.OpenAICompatGateway("http://model.test/v1/", "test-key", "m-1")


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(openai_compat.time, "sleep", lambda _seconds: None)


def _sse_events(*events: tuple[str, str]) -> str:
    """Build an SSE stream body from separate event:/data: lines."""
    lines: list[str] = []
    for ev, data in events:
        lines.append(f"event: {ev}")
        lines.append(f"data: {data}")
    lines.append("")  # final blank line
    return "\n".join(lines)


def _make_minimal_resp(body: str, status: int = 200):
    """Create a minimal response-like object with iter_lines."""
    class _Resp:
        def __init__(self, b, s=status):
            self._body = b
            self.status_code = s
        def iter_lines(self, chunk_size=None):
            yield from self._body.split("\n")
        def raise_for_status(self):
            pass
        def json(self):
            return {}
    return _Resp(body, status)


# ── SSE stream parser tests ──────────────────────────────────────────────


def test_sse_stream_with_delta_done_and_completed(monkeypatch):
    """Realistic Xingchi SSE: delta + done + completed with separate event: lines."""
    sse_body = _sse_events(
        ("response.output_text.delta", '{"type":"response.output_text.delta","delta":"Hi"}'),
        ("response.output_text.done", '{"type":"response.output_text.done","text":"Hi!"}'),
        ("response.completed",
     '{"type":"response.completed",'
     '"response":{"model":"gpt-6.1-sol",'
     '"usage":{"input_tokens":8,"output_tokens":6},'
     '"output":[{"type":"message",'
     '"content":[{"type":"output_text","text":"Hi!"}]}]}}'),
    )

    def fake_post(url, json=None, headers=None, timeout=None):
        resp = _make_minimal_resp(sse_body)
        # Also provide json() for the fallback path
        resp._json_body = {"response": {"usage": {"input_tokens": 8, "output_tokens": 6},
                                        "output": [{"type": "message",
                                                    "content": [{"type": "output_text",
                                                                "text": "Hi!"}]}]}}
        def json(self):
            return self._json_body
        resp.json = json
        return resp

    monkeypatch.setattr(httpx, "post", fake_post)
    from crosscheck.llm.openai_compat import _parse_sse_stream

    result = _parse_sse_stream(_make_minimal_resp(sse_body))
    text, usage = result
    assert text == "Hi!", f"Expected 'Hi!' got {text!r}"
    assert usage == {"input_tokens": 8, "output_tokens": 6}, (
        f"Expected usage {{input_tokens: 8, output_tokens: 6}} got {usage}"
    )


def test_sse_pure_delta_only(monkeypatch):
    """Pure delta-only stream (no done/completed) — should join deltas."""
    sse_body = _sse_events(
        ("response.output_text.delta", '{"type":"response.output_text.delta","delta":"Hello"}'),
        ("response.output_text.delta", '{"type":"response.output_text.delta","delta":" World"}'),
    )

    def fake_post(url, json=None, headers=None, timeout=None):
        return _make_minimal_resp(sse_body)

    monkeypatch.setattr(httpx, "post", fake_post)
    from crosscheck.llm.openai_compat import _parse_sse_stream

    result = _parse_sse_stream(_make_minimal_resp(sse_body))
    text, usage = result
    assert text == "Hello World", f"Expected 'Hello World' got {text!r}"
    assert usage is None


def test_sse_failed_event_raises_model_error(monkeypatch):
    """response.failed event should raise ModelError."""
    sse_body = _sse_events(
        ("response.failed", '{"type":"response.failed"}'),
    )

    def fake_post(url, json=None, headers=None, timeout=None):
        return _make_minimal_resp(sse_body)

    monkeypatch.setattr(httpx, "post", fake_post)
    from crosscheck.llm.openai_compat import _parse_sse_stream

    try:
        _parse_sse_stream(_make_minimal_resp(sse_body))
        raise AssertionError("Should have raised ModelError")
    except openai_compat.ModelError as e:
        assert "failed" in str(e).lower()


def test_sse_empty_text_raises_model_error(monkeypatch):
    """response.completed with empty/missing text should raise ModelError."""
    sse_body = _sse_events(
        ("response.completed",
     '{"type":"response.completed",'
     '"response":{"model":"gpt-6.1-sol",'
     '"usage":{"input_tokens":8,"output_tokens":6},'
     '"output":[]}}'),
    )

    def fake_post(url, json=None, headers=None, timeout=None):
        return _make_minimal_resp(sse_body)

    monkeypatch.setattr(httpx, "post", fake_post)
    from crosscheck.llm.openai_compat import _parse_sse_stream

    try:
        _parse_sse_stream(_make_minimal_resp(sse_body))
        raise AssertionError("Should have raised ModelError for empty text")
    except openai_compat.ModelError:
        pass


# ── Original gateway tests (unchanged) ──────────────────────────────────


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