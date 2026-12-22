"""Structured logging: one JSON line per record, correlated with the request id."""

from __future__ import annotations

import json
import logging

import pytest


def test_json_formatter_includes_the_request_id():
    from crosscheck.logging import JsonFormatter, request_id_var

    token = request_id_var.set("req-123")
    try:
        record = logging.LogRecord(
            "crosscheck.protocol", logging.INFO, __file__, 10, "accepted %s", ("run_1",), None
        )
        payload = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)

    assert payload["level"] == "INFO"
    assert payload["logger"] == "crosscheck.protocol"
    assert payload["msg"] == "accepted run_1"
    assert payload["request_id"] == "req-123"
    assert "ts" in payload


def test_json_formatter_without_a_request_id_is_still_valid_json():
    from crosscheck.logging import JsonFormatter

    record = logging.LogRecord("crosscheck.cli", logging.WARNING, __file__, 1, "hello", (), None)
    payload = json.loads(JsonFormatter().format(record))
    assert payload["msg"] == "hello"
    assert "request_id" not in payload


def test_json_formatter_keeps_tracebacks():
    import sys

    from crosscheck.logging import JsonFormatter

    try:
        raise ValueError("boom")
    except ValueError:
        record = logging.LogRecord(
            "crosscheck", logging.ERROR, __file__, 1, "failed", (), sys.exc_info()
        )
    payload = json.loads(JsonFormatter().format(record))
    assert "ValueError: boom" in payload["exc"]


@pytest.mark.parametrize("fmt", ["text", "json"])
def test_configure_installs_a_single_handler(fmt):
    from crosscheck.logging import JsonFormatter, configure

    configure("INFO", fmt)
    root = logging.getLogger()
    assert len(root.handlers) == 1
    assert isinstance(root.handlers[0].formatter, JsonFormatter) is (fmt == "json")
