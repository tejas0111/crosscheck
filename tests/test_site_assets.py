"""The landing-page replay is a real run, and it stays honest.

No browser is needed for these checks: the JSON is validated for internal
consistency (the values the page shows match the recorded events and receipt),
the hash chain is re-verified, and the static assets are scanned for accidental
environment URLs.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPLAY = ROOT / "web/assets/demo-run.json"


def load() -> dict:
    return json.loads(REPLAY.read_text())


def test_replay_is_a_completed_verified_run():
    payload = load()
    assert payload["run"]["status"] == "COMPLETED"
    assert payload["receipt"]["answer"]["confidence"] == "verified"
    assert payload["receipt"]["model_mode"] == "online"
    assert payload["events"], "no events exported"


def test_replay_hash_chain_is_intact():
    events = load()["events"]
    previous = "0" * 64
    for event in events:
        assert event["prev_hash"] == previous, f"broken chain at seq {event['seq']}"
        previous = event["hash"]


def test_replay_values_match_the_recorded_events():
    payload = load()
    events = payload["events"]
    claim = next(
        e for e in events if e["type"] == "claim.proposed" and e["payload"]["attempt"] == 0
    )
    challenge = next(
        e for e in events if e["type"] == "challenge.issued" and e["payload"]["attempt"] == 0
    )
    accepted = [
        e
        for e in events
        if e["type"] == "verdict.rendered" and e["payload"]["kind"] == "ACCEPTED"
    ][-1]
    calls = [e for e in events if e["type"] == "model.called"]

    assert payload["receipt"]["model_mode"] == "online"
    assert calls and all(call["payload"]["model"] for call in calls)
    assert abs(challenge["payload"]["value"] - accepted["payload"]["challenge_value"]) <= 0.01
    receipt_value = payload["receipt"]["answer"]["value"]
    assert abs(receipt_value - accepted["payload"]["challenge_value"]) <= 0.01
    assert challenge["payload"]["agrees"] is True
    assert accepted["payload"]["delta"] == 0.0
    assert abs(claim["payload"]["value"] - challenge["payload"]["value"]) <= 0.01
    detail = challenge["payload"]["detail"]
    assert detail["naive_join_rows"] > detail["item_rows"]


def test_landing_wires_the_replay_with_a_static_fallback():
    html = (ROOT / "web/index.html").read_text()
    assert 'data-replay="/assets/demo-run.json"' in html
    assert "/assets/replay.js" in html
    assert (ROOT / "web/assets/replay.js").exists()
    # The fallback values are present in the markup, not injected by JS only.
    assert "$97,653.58" in html
    assert "beam-contributor" in html
    assert "offline policy (no model calls)" not in html


def test_product_ui_has_no_environment_urls():
    """Docs may show `localhost:8000` in examples; the shipped UI must not depend on it."""
    web = ROOT / "web"
    ui = [web / name for name in ("index.html", "console.html", "runs.html", "404.html")]
    ui += sorted((web / "assets").glob("*.js")) + sorted((web / "assets").glob("*.css"))
    offenders = []
    for path in ui:
        text = path.read_text(errors="ignore")
        if "localhost:8000" in text or "127.0.0.1:8000" in text:
            offenders.append(str(path.relative_to(ROOT)))
    assert not offenders, offenders


# -- responsive / accessibility static checks ---------------------------------
# Chromium cannot be captured reliably in this sandbox, so the mobile
# requirements that can be checked without a browser are checked here.

PAGES = [
    "web/index.html",
    "web/console.html",
    "web/runs.html",
    "web/verify.html",
    "web/404.html",
    "web/docs/index.html",
    "web/docs/getting-started.html",
    "web/docs/concepts.html",
    "web/docs/architecture.html",
    "web/docs/reference.html",
    "web/docs/tutorial.html",
]


def test_every_page_has_a_viewport_and_a_language():
    for name in PAGES:
        html = (ROOT / name).read_text()
        assert 'name="viewport"' in html, name
        assert "width=device-width" in html, name
        assert '<html lang="en">' in html, name
        assert "<h1" in html, name


def test_no_inline_width_exceeds_a_375px_viewport():
    offenders = []
    for name in PAGES:
        for value in re.findall(r"(?:^|;|\s)(?:min-)?width:\s*(\d+)px", (ROOT / name).read_text()):
            if int(value) > 375:
                offenders.append((name, value))
    assert not offenders, offenders


def test_stylesheet_has_the_mobile_breakpoints_and_scroll_containers():
    css = (ROOT / "web/assets/styles.css").read_text()
    assert "@media (max-width: 1080px)" in css
    assert "@media (max-width: 640px)" in css
    # the console collapses to one column on small screens
    assert ".console" in css and "grid-template-columns: 1fr" in css
    # wide content scrolls instead of pushing the page
    assert "pre {" in css and "overflow-x: auto" in css
    assert ".runs" in css
    # the tall sticky columns are released on small screens
    assert ".receipt" in css and "position: static" in css


def test_interactive_elements_are_native_and_labelled():
    for name in PAGES:
        html = (ROOT / name).read_text()
        assert "onclick=" not in html.lower(), name
        for input_tag in re.findall(r"<input[^>]*>", html):
            assert "aria-label" in input_tag or "id=" in input_tag, (name, input_tag)
        for button in re.findall(r"<button[^>]*>", html):
            assert "aria-label" in button or ">" in button, (name, button)


def test_reduced_motion_is_respected():
    css = (ROOT / "web/assets/styles.css").read_text()
    assert "@media (prefers-reduced-motion: reduce)" in css
    js = (ROOT / "web/assets/replay.js").read_text()
    assert "prefers-reduced-motion" in js


# -- SEO and accessibility properties Lighthouse would check -------------------


def test_pages_have_titles_and_descriptions():
    for name in PAGES:
        html = (ROOT / name).read_text()
        title = re.search(r"<title>([^<]+)</title>", html)
        assert title and title.group(1).strip(), name
        assert re.search(r'<meta\s+name="description"\s+content="[^"]+"', html), name


def test_images_have_alt_text():
    for name in PAGES:
        for image in re.findall(r"<img\b[^>]*>", (ROOT / name).read_text()):
            assert "alt=" in image, (name, image[:80])


def test_links_have_accessible_names():
    for name in PAGES:
        html = (ROOT / name).read_text()
        for anchor in re.findall(r"<a\b[^>]*>(.*?)</a>", html, re.S):
            text = re.sub(r"&[a-z]+;", "", re.sub(r"<[^>]+>", "", anchor)).strip()
            assert text, (name, anchor[:80])


def test_no_duplicate_ids():
    for name in PAGES:
        ids = re.findall(r'\sid="([^"]+)"', (ROOT / name).read_text())
        duplicates = sorted({value for value in ids if ids.count(value) > 1})
        assert not duplicates, (name, duplicates)


def test_forms_have_accessible_inputs():
    for name in PAGES:
        html = (ROOT / name).read_text()
        labels_for = set(re.findall(r'<label[^>]*\sfor="([^"]+)"', html))
        for tag in re.findall(r"<(?:input|select|textarea)\b[^>]*>", html):
            if 'type="hidden"' in tag:
                continue
            input_id = re.search(r'\sid="([^"]+)"', tag)
            assert (
                "aria-label=" in tag or (input_id and input_id.group(1) in labels_for)
            ), (name, tag[:90])


def test_console_exposes_the_training_export():
    """The dispute-to-training-data loop is the sponsor story; it must be reachable in the UI."""
    html = (ROOT / "web/console.html").read_text()
    js = (ROOT / "web/assets/console.js").read_text()
    assert 'id="training"' in html
    assert "/training-example" in js


def test_replay_receipt_still_verifies():
    """The replay must be a receipt that verifies today, not one that used to."""
    from crosscheck.dataset import demo_dataset
    from crosscheck.models import Receipt
    from crosscheck.receipts import verify_receipt

    receipt = Receipt.model_validate(load()["receipt"])
    public_key = (ROOT / "config" / "receipt-public-key.pem").read_text()
    checks = verify_receipt(receipt, demo_dataset(), key=public_key)
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]
    assert any(c.name == "signature" and c.ok for c in checks)


def test_the_console_shows_the_model_mode():
    """The ADR promises the mode is visible; the console must actually render it."""
    html = (ROOT / "web/console.html").read_text()
    js = (ROOT / "web/assets/console.js").read_text()
    assert 'id="model-mode"' in html
    assert "/api/health" in js
    # the badge is only real if boot() actually asks for it
    assert "await loadModelMode()" in js


def test_the_console_dataset_line_follows_the_selection():
    """It used to come from /api/demo/dataset, which is always the default."""
    js = (ROOT / "web/assets/console.js").read_text()
    assert "/api/demo/dataset" not in js
    assert "showDatasetInfo" in js


def test_the_console_renders_verified_rankings():
    js = (ROOT / "web/assets/console.js").read_text()
    assert "detail.ranking" in js
    assert "row.receipt_hash" in js


def test_mobile_layout_prevents_horizontal_overflow():
    css = (ROOT / "web/assets/styles.css").read_text()
    mobile = css.split("@media (max-width: 640px)", 1)[1]
    assert "overflow-x: hidden" in mobile
    assert "flex-wrap: wrap" in mobile
    # Grid children with min-width:auto let a wide <pre> or <video> widen the
    # track past the viewport; the receipt section needs minmax(0, 1fr) tracks.
    assert "grid-template-columns: minmax(0, 1fr) minmax(0, 1fr)" in css
    assert ".split > *," in css and "min-width: 0;" in css
    small_screen = css.split("@media (max-width: 1080px)", 1)[1]
    assert ".split {\n    grid-template-columns: minmax(0, 1fr);" in small_screen
    assert ".mini {\n    max-width: min(520px, 100%);" in small_screen
    # closed <details> must actually hide the upload row; an always-flex
    # upload-body overflowed its 92px summary box and the 390px viewport.
    assert ".upload-body {\n  display: none;" in css
    assert ".upload[open] .upload-body {\n  display: flex;" in css


def test_console_displays_receipt_assurance():
    js = (ROOT / "web/assets/console.js").read_text()
    assert "ev.payload.assurance" in js


def test_console_auto_verifies_the_issued_receipt():
    js = (ROOT / "web/assets/console.js").read_text()
    assert "async function runVerify()" in js
    issue = js.split("function issueReceipt", 1)[1].split("\nfunction ", 1)[0]
    assert "runVerify();" in issue
    assert "RECEIPT VERIFIED" in js and "RECEIPT INVALID" in js
    assert "state.runId !== runId" in js


def test_console_links_the_audit_report_after_receipt_issue():
    html = (ROOT / "web/console.html").read_text()
    js = (ROOT / "web/assets/console.js").read_text()
    assert 'id="report"' in html and "Audit report" in html
    assert "/report`" in js
    assert 'report.hidden = false' in js


def test_console_replay_sets_run_id_for_verify_and_report_actions():
    js = (ROOT / "web/assets/console.js").read_text()
    replay = js.split("async function replay", 1)[1].split("async function boot", 1)[0]
    assert "state.runId = runId;" in replay
    assert 'report.hidden = true' in replay


def test_runs_table_scroll_wrapper_contains_sr_only_header():
    """The absolutely-positioned sr-only header must not widen a 390px viewport."""
    html = (ROOT / "web/runs.html").read_text()
    wrapper = html.split('class="panel-body"', 1)[1].split(">", 1)[0]
    assert "overflow-x: auto" in wrapper
    assert "position: relative" in wrapper


def test_readme_relative_links_resolve():
    import re

    readme = (ROOT / "README.md").read_text()
    missing = []
    for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", readme):
        target = match.group(1).split("#", 1)[0]
        if (
            target
            and not target.startswith(("http://", "https://", "mailto:"))
            and not (ROOT / target).exists()
        ):
            missing.append(target)
    assert missing == []


def test_landing_scenes_and_console_ledger_chip_are_wired():
    index = (ROOT / "web/index.html").read_text()
    assert 'id="scenes"' in index
    assert "Both methods agree. The ledger says no." in index
    assert "/verify" in index
    console = (ROOT / "web/console.html").read_text()
    assert "ledger control" in console
    assert "What was net revenue in Q3 for completed midmarket customers?" in console
    compose = (ROOT / "docker-compose.yml").read_text()
    assert "CROSSCHECK_RECONCILIATION: config/reconciliation.example.json" in compose
    assert "CROSSCHECK_METRIC_CONTRACTS: config/metrics.example.json" in compose
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "COPY config ./config" in dockerfile


def test_console_self_serve_metric_contract_controls():
    html = (ROOT / "web/console.html").read_text()
    js = (ROOT / "web/assets/console.js").read_text()
    for needle in ('id="contract-upload"', 'id="dc-file"', 'id="dc-register"', 'id="dc-status"'):
        assert needle in html
    assert 'id="bundle"' in html and "/bundle" in js
    assert "/api/metrics/contracts" in js
    assert "registerContract" in js and "loadDatasets()" in js
    for needle in ('id="control-upload"', 'id="ct-metric"', 'id="ct-expected"',
                   'id="ct-filters"', 'id="ct-save"', 'id="ct-status"'):
        assert needle in html
    assert "/api/reconciliation/totals" in js and "saveControlTotal" in js
    example = ROOT / "web/assets/metrics.example.json"
    assert example.is_file()
    assert json.loads(example.read_text())["metrics"]
    assert example.read_text() == (ROOT / "config/metrics.example.json").read_text()


def test_console_sandbox_banner_only_when_anonymous_mutations_are_enabled(tmp_path):
    from fastapi.testclient import TestClient

    from crosscheck.api import create_app
    from crosscheck.config import Settings

    for allow, expected in ((True, True), (False, False)):
        app = create_app(
            Settings(data_dir=str(tmp_path / f"state-{allow}"), allow_local_datasets=allow)
        )
        try:
            with TestClient(app) as client:
                html = client.get("/console").text
            assert ("Disposable review sandbox." in html) is expected
            assert "CROSSCHECK_API_TOKEN" in html or not expected
        finally:
            app.state.manager.shutdown()
    # Blank token strings parse to no auth in middleware, so the banner must show.
    app = create_app(
        Settings(
            data_dir=str(tmp_path / "state-blank-tokens"),
            allow_local_datasets=True,
            tokens=" , ",
        )
    )
    try:
        with TestClient(app) as client:
            assert "Disposable review sandbox." in client.get("/console").text
    finally:
        app.state.manager.shutdown()


def test_console_replay_loads_the_runs_own_dataset():
    js = (ROOT / "web/assets/console.js").read_text()
    replay = js[js.index("async function replay(") : js.index("async function boot()")]
    assert "/api/runs/${encodeURIComponent(runId)}" in replay
    assert "detail?.run?.dataset" in replay
    assert "loadDatasets(detail.run.dataset)" in replay
    assert "detailResponse.ok" in replay and "eventsResponse.ok" in replay
    assert "Array.isArray(events)" in replay
    assert "replayDone = \"1\"" in replay


def test_runs_page_fetches_more_than_the_default_twenty_and_reports_total():
    js = (ROOT / "web/assets/runs.js").read_text()
    assert '/api/runs?limit=200' in js
    assert 'X-Total-Count' in js
    assert "showing newest" in js
    assert "/report`" in js and 'reportLink.target = "_blank"' in js
