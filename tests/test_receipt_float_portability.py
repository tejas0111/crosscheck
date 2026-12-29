"""A receipt must not depend on the last bit of one SQL engine's float arithmetic."""

from __future__ import annotations

from crosscheck.dataset import demo_dataset
from crosscheck.models import ReceiptStep, canonical_json, sha256_text
from crosscheck.receipts import _verify_with, sql_artifact_content
from crosscheck.tools.sql import SQLSandbox


def test_sql_artifact_content_normalises_engine_last_bit_noise():
    duckdb_like = {
        "sql": "SELECT 1",
        "columns": ["x"],
        "rows": [[3.7193816181255293]],
        "row_count": 1,
        "truncated": False,
        "elapsed_ms": 12.6,
    }
    sqlite_like = dict(duckdb_like, rows=[[3.71938161812553]], elapsed_ms=0.2)
    normalised = sql_artifact_content(duckdb_like)
    assert normalised == sql_artifact_content(sqlite_like)
    assert "elapsed_ms" not in normalised
    # Integers and short decimals are untouched by stabilisation.
    short = {"rows": [[3.72, 5, 97653.58]]}
    assert sql_artifact_content(short)["rows"] == [[3.72, 5, 97653.58]]


def test_a_legacy_raw_artifact_hash_still_verifies_when_engine_matches():
    dataset = demo_dataset()
    sql = "SELECT SUM(qty * unit_price) / 7.0 AS ratio FROM order_items"
    sandbox = SQLSandbox(dataset)
    try:
        result = sandbox.execute(sql)
        raw = dict(result.to_dict())
        raw.pop("elapsed_ms", None)
        raw_value = raw["rows"][0][0]
        assert raw_value != float(f"{raw_value:.12g}"), "query must expose a long float"
        step = ReceiptStep(
            claim="legacy hash",
            method="sql",
            value=float(result.scalar() or 0.0),
            artifact_sha256=sha256_text(canonical_json(raw)),
            inputs={"sql": sql},
        )
        checks = _verify_with([step], dataset, sandbox, "accepted")
        tampered = step.model_copy(update={"artifact_sha256": "0" * 64})
        bad_checks = _verify_with([tampered], dataset, sandbox, "accepted")
    finally:
        sandbox.close()
    hash_check = next(c for c in checks if c.name == "accepted[0].sql.hash")
    assert hash_check.ok
    assert not next(c for c in bad_checks if c.name == "accepted[0].sql.hash").ok


def test_new_sql_artifact_hashes_are_stable_and_tamper_evident():
    dataset = demo_dataset()
    sql = "SELECT SUM(qty * unit_price) / 7.0 AS ratio FROM order_items"
    sandbox = SQLSandbox(dataset)
    try:
        result = sandbox.execute(sql)
        content = sql_artifact_content(result.to_dict())
        digest = sha256_text(canonical_json(content))
        step = ReceiptStep(
            claim="stable hash",
            method="sql",
            value=float(result.scalar() or 0.0),
            artifact_sha256=digest,
            inputs={"sql": sql},
        )
        checks = _verify_with([step], dataset, sandbox, "accepted")
    finally:
        sandbox.close()
    assert next(c for c in checks if c.name == "accepted[0].sql.hash").ok
    assert len(digest) == 64
