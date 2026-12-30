"""The human-readable audit report in a verification bundle escapes all receipt text."""

from __future__ import annotations

import io
import zipfile

from crosscheck.bundle import render_report_html, verification_bundle
from crosscheck.dataset import demo_dataset
from crosscheck.models import FinalAnswer, Receipt, ReceiptStep, Ruling


def _receipt(dataset_sha: str, question: str) -> Receipt:
    return Receipt(
        run_id="run_report",
        question=question,
        dataset="demo",
        dataset_sha256=dataset_sha,
        answer=FinalAnswer(
            value=97653.58,
            unit="USD",
            display="$97,653.58",
            confidence="verified",
            attempts=2,
        ),
        steps=[
            ReceiptStep(
                claim="Net revenue is $97,653.58",
                method="sql",
                value=97653.58,
                artifact_sha256="a" * 64,
            ),
            ReceiptStep(
                claim="Recompute agrees",
                method="recompute",
                value=97653.58,
                artifact_sha256="b" * 64,
            ),
        ],
        rejected_steps=[
            ReceiptStep(
                claim="Net revenue is $115,722.63",
                method="sql",
                value=115722.63,
                artifact_sha256="c" * 64,
            )
        ],
        rulings=[Ruling(culprit="analyst", critique="refund join inflated rows", actionable=True)],
        events_hash="d" * 64,
        metric="revenue",
        filters={"segment": "enterprise"},
        receipt_hash="e" * 64,
        version=1,
    )


def test_report_escapes_untrusted_receipt_text():
    ds = demo_dataset(n_orders=20)
    question = "<script>alert('x')</script> & \"quote\""
    receipt = _receipt(ds.sha256(), question)
    report = render_report_html(receipt, "crosscheck verify receipt.json --dataset data")
    assert "Crosscheck audit report" in report
    assert "$97,653.58" in report
    assert "refund join inflated rows" in report
    assert "115,722.63" in report
    assert "<script>" not in report
    assert "&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;" in report


def test_bundle_contains_human_report_and_command_in_readme():
    ds = demo_dataset(n_orders=20)
    receipt = _receipt(ds.sha256(), "What was net revenue?")
    payload = verification_bundle(receipt, ds)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = set(archive.namelist())
        assert {"receipt.json", "report.html", "README.txt", "data/orders.csv"} <= names
        report = archive.read("report.html").decode()
        readme = archive.read("README.txt").decode()
    assert "What was net revenue?" in report
    assert "report.html" in readme
    assert "crosscheck verify receipt.json --dataset data" in report


def test_report_contains_inline_favicon():
    """Assert the standalone report HTML contains a data-URI favicon and no absolute /favicon.ico."""
    ds = demo_dataset(n_orders=20)
    question = "<script>alert('x')</script> & \"quote\""
    receipt = _receipt(ds.sha256(), question)
    report = render_report_html(receipt, "crosscheck verify receipt.json --dataset data")
    assert 'rel="icon" href="data:,' in report, "Report missing inline data-URI favicon"
    assert "/favicon.ico" not in report, "Report contains absolute /favicon.ico reference"
    assert "<script>" not in report
    assert "&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;" in report
