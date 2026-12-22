"""The landing-page replay is a real run, and it stays honest.

No browser is needed for these checks: the JSON is validated for internal
consistency (the values the page shows match the recorded events and receipt),
the hash chain is re-verified, and the static assets are scanned for accidental
environment URLs.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPLAY = ROOT / "web/assets/demo-run.json"


def load() -> dict:
    return json.loads(REPLAY.read_text())


def test_replay_is_a_completed_verified_run():
    payload = load()
    assert payload["run"]["status"] == "COMPLETED"
    assert payload["receipt"]["answer"]["confidence"] == "verified"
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
    disputed = next(
        e
        for e in events
        if e["type"] == "verdict.rendered" and e["payload"]["kind"] == "DISPUTED"
    )
    ruling = next(e for e in events if e["type"] == "adjudication.ruled")

    # The story the page tells is the run's actual story.
    assert abs(challenge["payload"]["value"] - accepted["payload"]["challenge_value"]) <= 0.01
    receipt_value = payload["receipt"]["answer"]["value"]
    assert abs(receipt_value - accepted["payload"]["challenge_value"]) <= 0.01
    assert abs(claim["payload"]["value"] - disputed["payload"]["proposal_value"]) <= 0.01
    assert abs(claim["payload"]["value"] - challenge["payload"]["value"]) > 1
    detail = challenge["payload"]["detail"]
    assert detail["naive_join_rows"] > detail["item_rows"]
    assert ruling["payload"]["culprit"] == "analyst"
    assert ruling["payload"]["actionable"] is True


def test_landing_wires_the_replay_with_a_static_fallback():
    html = (ROOT / "web/index.html").read_text()
    assert 'data-replay="/assets/demo-run.json"' in html
    assert "/assets/replay.js" in html
    assert (ROOT / "web/assets/replay.js").exists()
    # The fallback values are present in the markup, not injected by JS only.
    assert "$115,722.63" in html and "$97,653.58" in html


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
