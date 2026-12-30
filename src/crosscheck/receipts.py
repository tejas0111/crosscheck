"""Build and re-verify receipts.

A receipt is a sealed, re-runnable record of an accepted answer. Verification
re-executes both methods against the dataset and checks the artifact hashes, so a
receipt for a changed dataset fails loudly instead of silently passing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .dataset import Dataset
from .intent import dataset_reference_date, dataset_years, parse_intent
from .metrics import BUILTIN_LABELS, custom_metric
from .models import Receipt, canonical_json, sha256_text
from .protocol import within_tolerance
from .tools.recompute import recompute_metric
from .tools.sql import SQLSandbox, has_constant_case_branch

FILTER_KEYS = ("segment", "start", "end", "status", "region")


@dataclass
class Check:
    name: str
    ok: bool
    detail: str

    def line(self) -> str:
        mark = "PASS" if self.ok else "FAIL"
        return f"[{mark}] {self.name}: {self.detail}"


def _stable_floats(value: Any, digits: int = 12) -> Any:
    """Round floats to 12 significant digits so engine last-bit noise is not hashed.

    DuckDB and SQLite can differ in the final binary digit of a ratio (for example
    ``sum * 100.0 / count``), which would otherwise make a receipt produced by one
    engine fail its artifact hash under the other.
    """
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return value
        return float(f"{value:.{digits}g}")
    if isinstance(value, (list, tuple)):
        return [_stable_floats(item, digits) for item in value]
    if isinstance(value, dict):
        return {key: _stable_floats(item, digits) for key, item in value.items()}
    return value


def sql_artifact_content(result_dict: dict) -> dict:
    """The deterministic part of a SQL result (no latency, engine-stable numbers)."""
    content = dict(result_dict)
    content.pop("elapsed_ms", None)
    if "rows" in content:
        content["rows"] = _stable_floats(content["rows"])
    return content


def _verify_steps(
    steps,
    dataset: Dataset,
    label: str,
    metric: str | None = None,
    filters: dict[str, str] | None = None,
    sql_sandbox: Any | None = None,
) -> list[Check]:
    checks: list[Check] = []
    owned = sql_sandbox is None
    sandbox = sql_sandbox if sql_sandbox is not None else SQLSandbox(dataset)
    try:
        checks.extend(_verify_with(steps, dataset, sandbox, label, metric, filters))
    finally:
        if owned:
            sandbox.close()
    return checks


def _verify_with(
    steps,
    dataset: Dataset,
    sandbox: SQLSandbox,
    label: str,
    metric: str | None = None,
    filters: dict[str, str] | None = None,
) -> list[Check]:
    checks: list[Check] = []
    for index, step in enumerate(steps):
        name = f"{label}[{index}]"
        if step.method == "sql":
            try:
                result = sandbox.execute(str(step.inputs.get("sql", "")))
            except Exception as exc:  # noqa: BLE001 - report, never crash the verifier
                checks.append(Check(f"{name}.sql", False, f"query failed: {exc}"))
                continue
            sql_text = str(step.inputs.get("sql", ""))
            if not sandbox.uses_dataset(sql_text):
                checks.append(
                    Check(
                        f"{name}.sql.uses-dataset",
                        False,
                        "the query reads no table of the dataset",
                    )
                )
            no_branch = not has_constant_case_branch(sql_text)
            checks.append(
                Check(
                    f"{name}.sql.no-literal-branch",
                    no_branch,
                    "the query derives every branch from dataset columns"
                    if no_branch
                    else "a CASE branch returns a numeric literal (memorized answer)",
                )
            )
            content = sql_artifact_content(result.to_dict())
            scalar = result.scalar()
            if scalar is None:
                checks.append(
                    Check(
                        f"{name}.sql.no-data",
                        False,
                        "the query returned no rows; NULL is not zero",
                    )
                )
                value = 0.0
            else:
                value = float(scalar)
                want = {k: v for k, v in (filters or {}).items() if k in FILTER_KEYS}
                expected = (
                    (
                        lambda ds, want=want, metric=metric: float(
                            recompute_metric(ds, metric=metric, **want)["value"]
                        )
                    )
                    if label == "accepted" and metric
                    else None
                )
                kwargs: dict[str, Any] = {}
                if hasattr(sandbox, "recompute_value"):
                    kwargs["recompute_spec"] = (metric, want)
                derives = sandbox.derives_value(sql_text, value, expected, **kwargs)
                checks.append(
                    Check(
                        f"{name}.sql.derives-value",
                        derives,
                        "the query's value tracks the independent derivation on fresh "
                        "challenge copies"
                        if derives
                        else "the query's value does not track the independent "
                        "derivation on fresh challenge copies",
                    )
                )
        elif step.method == "recompute":
            try:
                evidence = recompute_metric(dataset, **step.inputs)
            except Exception as exc:  # noqa: BLE001 - report, never crash the verifier
                checks.append(Check(f"{name}.recompute", False, f"recompute failed: {exc}"))
                continue
            content = evidence
            value = float(evidence["value"])
        else:
            checks.append(Check(f"{name}.method", False, f"unknown method {step.method}"))
            continue
        digest = sha256_text(canonical_json(content))
        hash_ok = digest == step.artifact_sha256
        if not hash_ok and step.method == "sql":
            # Receipts sealed before float stabilisation stored the raw engine digest;
            # accept that legacy digest when it reproduces exactly.
            legacy = dict(result.to_dict())
            legacy.pop("elapsed_ms", None)
            hash_ok = sha256_text(canonical_json(legacy)) == step.artifact_sha256
        checks.append(
            Check(
                f"{name}.{step.method}.hash",
                hash_ok,
                f"expected {step.artifact_sha256[:16]}..., got {digest[:16]}...",
            )
        )
        checks.append(
            Check(
                f"{name}.{step.method}.value",
                within_tolerance(value, step.value),
                f"expected {step.value:,.2f}, got {value:,.2f}",
            )
        )
    return checks


def verify_receipt(
    receipt: Receipt,
    dataset: Dataset,
    key: str = "",
    sql_sandbox: Any | None = None,
    events: Any | None = None,
    approved_definitions: set[str] | None = None,
    reconciliation: dict[str, Any] | None = None,
    oracle: Dataset | None = None,
    oracle_db: Any | None = None,
    require_oracle: bool = False,
    require_signature: bool = False,
) -> list[Check]:
    checks: list[Check] = [
        Check("seal", receipt.verify_seal(), f"receipt hash {receipt.receipt_hash[:16]}..."),
        Check(
            "dataset",
            dataset.sha256() == receipt.dataset_sha256,
            f"expected {receipt.dataset_sha256[:16]}..., got {dataset.sha256()[:16]}...",
        ),
    ]
    # Attempts, rejected evidence and rulings move together. Without this a forger could
    # keep attempts=2 but strip the rejected attempt and re-seal, turning a proof of
    # correction into a clean-looking first-pass receipt.
    attempts = receipt.answer.attempts
    expected_rejected = 2 * (attempts - 1) if attempts >= 1 else -1
    expected_rulings = attempts - 1 if attempts >= 1 else -1
    attempts_ok = (
        attempts >= 1
        and len(receipt.rejected_steps) == expected_rejected
        and len(receipt.rulings) == expected_rulings
    )
    checks.append(
        Check(
            "attempts",
            attempts_ok,
            f"attempts={attempts} requires {expected_rejected} rejected step(s) and "
            f"{expected_rulings} ruling(s); got {len(receipt.rejected_steps)} and "
            f"{len(receipt.rulings)}",
        )
    )
    # Provenance fields are sealed, but they must at least be known values consistent
    # with the oracle binding. Cryptographically binding model_mode to the run needs
    # the event log (verify with a database) or a receipt signature.
    mode_ok = receipt.model_mode in {"", "offline-policy", "online", "online-fallback"}
    if receipt.assurance == "independent-source":
        assurance_ok = bool(receipt.oracle_sha256)
    elif receipt.assurance == "same-snapshot":
        assurance_ok = not receipt.oracle_sha256
    else:
        assurance_ok = receipt.assurance == ""
    checks.append(
        Check(
            "provenance.fields",
            mode_ok and assurance_ok,
            (
                "model_mode and assurance are known values consistent with the oracle "
                "binding (event-log verification separately checks model provenance)"
            )
            if mode_ok and assurance_ok
            else f"inconsistent provenance fields: model_mode={receipt.model_mode!r}, "
            f"assurance={receipt.assurance!r}, oracle_sha256={bool(receipt.oracle_sha256)}",
        )
    )
    evidence = receipt.has_external_truth_evidence()
    if receipt.external_truth is None:
        external_ok = True
        external_detail = (
            f"legacy receipt omits external_truth; derived {evidence} from sealed "
            f"oracle_sha256={bool(receipt.oracle_sha256)}, "
            f"control total={receipt.reconciliation_expected is not None}"
        )
    else:
        external_ok = receipt.external_truth == evidence
        external_detail = (
            f"external_truth={receipt.external_truth} matches sealed external evidence "
            f"(oracle={bool(receipt.oracle_sha256)}, "
            f"control total={receipt.reconciliation_expected is not None})"
            if external_ok
            else f"external_truth={receipt.external_truth} disagrees with sealed external "
            f"evidence (oracle={bool(receipt.oracle_sha256)}, "
            f"control total={receipt.reconciliation_expected is not None})"
        )
    checks.append(Check("external_truth.consistent", external_ok, external_detail))
    if receipt.signature or require_signature:
        signed = receipt.verify_signature(key)
        checks.append(
            Check(
                "signature",
                signed,
                "the signature over the receipt hash matches the key"
                if signed
                else "signature missing, or not made with this key",
            )
        )
    metric = receipt.metric
    if metric and metric not in BUILTIN_LABELS and custom_metric(metric) is None:
        detail = f"unknown metric {metric!r}; check CROSSCHECK_METRIC_CONTRACTS"
        checks.append(Check("metric", False, detail))
        return checks
    # The rejected attempt is re-executed too: the receipt proves the correction.
    checks.extend(
        _verify_steps(receipt.rejected_steps, dataset, "rejected", sql_sandbox=sql_sandbox)
    )
    checks.extend(
        _verify_steps(
            receipt.steps,
            dataset,
            "accepted",
            metric=receipt.metric,
            filters=receipt.filters,
            sql_sandbox=sql_sandbox,
        )
    )

    # A receipt is only evidence if it carries both methods and they agree: a resealed
    # file with the independent method deleted would otherwise pass every per-step check.
    if receipt.metric:
        recompute_steps = [step for step in receipt.steps if step.method == "recompute"]
        bound = bool(recompute_steps) and all(
            str(step.inputs.get("metric", "")) == receipt.metric
            and all(
                step.inputs.get(key) == value
                for key, value in receipt.filters.items()
                if key in FILTER_KEYS
            )
            for step in recompute_steps
        )
        checks.append(
            Check(
                "metric",
                bound,
                f"steps must compute {receipt.metric} with "
                f"{receipt.filters or 'no filters'}",
            )
        )
    if receipt.metric:
        # A receipt is evidence for the *question it seals*: the question text must
        # parse to the same metric and filters the steps actually computed.
        want_filters = {k: v for k, v in receipt.filters.items() if k in FILTER_KEYS}
        years = dataset_years(dataset)
        default_year = next(iter(years)) if len(years) == 1 else None
        try:
            reference_date = dataset_reference_date(dataset)
            parsed = parse_intent(
                receipt.question, (receipt.metric,), default_year, reference_date
            )
            question_ok = parsed.metric == receipt.metric and parsed.filters() == want_filters
            question_detail = (
                f"question maps to {parsed.metric} with {parsed.filters() or 'no filters'}"
            )
        except Exception as exc:  # noqa: BLE001 - a refused parse is a failed check
            question_ok = False
            question_detail = f"question cannot bind to {receipt.metric}: {exc}"
        checks.append(Check("question.binds-metric", question_ok, question_detail))
    if events is not None:
        chain_ok = bool(events.verify_chain(receipt.run_id))
        checks.append(
            Check(
                "events.chain-valid",
                chain_ok,
                "the hash chain of every event in this run verifies"
                if chain_ok
                else "the event hash chain is broken",
            )
        )
    if events is not None and receipt.model_mode:
        log = events.read(receipt.run_id)
        created = next((event for event in log if event.type == "run.created"), None)
        intended = (created.payload.get("model") if created else None) or "offline-policy"
        if intended == "offline-policy":
            expected_mode = "offline-policy"
        elif any(event.type == "model.fallback" for event in log):
            expected_mode = "online-fallback"
        else:
            expected_mode = "online"
        checks.append(
            Check(
                "model.provenance",
                receipt.model_mode == expected_mode,
                f"receipt claims {receipt.model_mode}, log shows {expected_mode}",
            )
        )
    from .metrics import definition_for

    want_definition = definition_for(receipt.metric)
    if want_definition or receipt.definition:
        checks.append(
            Check(
                "definition.bound",
                bool(want_definition) and receipt.definition == want_definition,
                f"receipt names {receipt.definition!r}, metric requires "
                f"{want_definition!r}",
            )
        )
    from .definition_policy import approved_definition_check

    approval = approved_definition_check(receipt, approved_definitions)
    if approval is not None:
        checks.append(approval)
    
    # Only a control total sealed into the receipt at acceptance is re-checked here.
    # Later config edits cannot retroactively validate or invalidate old receipts.
    if receipt.reconciliation_expected is not None:
        certified = float(receipt.reconciliation_expected)
        checks.append(
            Check(
                "reconciliation.external",
                within_tolerance(receipt.answer.value, certified),
                f"sealed labelled control total {certified:,.2f} vs receipt "
                f"{receipt.answer.value:,.2f}",
            )
        )
    present = False
    if receipt.oracle_sha256:
        db_present = oracle_db is not None and oracle_db.sha256 == receipt.oracle_sha256
        present = (oracle is not None and oracle.sha256() == receipt.oracle_sha256) or db_present
        checks.append(
            Check(
                "oracle.present",
                present,
                f"receipt binds independent oracle {receipt.oracle_sha256[:16]}...",
            )
        )
        if present:
            want = {k: v for k, v in (receipt.filters or {}).items() if k in FILTER_KEYS}
            oracle_value = (
                float(recompute_metric(oracle, metric=receipt.metric, **want)["value"])
                if oracle is not None and not db_present
                else (oracle_db.value(receipt.metric, want) if oracle_db is not None else None)
            )
            if oracle_value is not None:
                checks.append(
                    Check(
                        "oracle.source-agrees",
                        within_tolerance(receipt.answer.value, oracle_value),
                        f"independent oracle {oracle_value:,.2f} vs receipt "
                        f"{receipt.answer.value:,.2f}",
                    )
                )
    if require_oracle:
        checks.append(
            Check(
                "oracle.policy",
                bool(receipt.oracle_sha256) and present,
                (
                    "independent oracle required by policy"
                    if not present
                    else "independent oracle bound"
                ),
            )
        )
    methods = [step.method for step in receipt.steps]
    checks.append(
        Check(
            "methods",
            {"sql", "recompute"} <= set(methods),
            f"accepted methods: {', '.join(methods) or 'none'} (need sql and recompute)",
        )
    )
    if receipt.model_derivation.get("sql"):
        md_sql = str(receipt.model_derivation["sql"])
        want = {k: v for k, v in (receipt.filters or {}).items() if k in FILTER_KEYS}
        expected_md = lambda ds: float(  # noqa: E731
            recompute_metric(ds, metric=receipt.metric, **want)["value"]
        )
        md_kwargs: dict[str, Any] = {}
        md_sandbox = sql_sandbox if sql_sandbox is not None else SQLSandbox(dataset)
        if hasattr(md_sandbox, "recompute_value"):
            md_kwargs["recompute_spec"] = (receipt.metric, want)
        try:
            md_ok = md_sandbox.derives_value(
                md_sql, receipt.answer.value, expected_md, **md_kwargs
            )
        except Exception:  # noqa: BLE001 - report, never crash the verifier
            md_ok = False
        finally:
            if sql_sandbox is None:
                md_sandbox.close()
        checks.append(
            Check(
                "model.derivation-reexecuted",
                md_ok,
                "the model-proposed second derivation tracks the independent "
                "recompute on challenge copies"
                if md_ok
                else "the model-proposed second derivation failed re-execution",
            )
        )
    values = [step.value for step in receipt.steps]
    checks.append(
        Check(
            "agreement",
            len(values) >= 2 and within_tolerance(max(values), min(values)),
            f"accepted values span {max(values) - min(values):,.2f}"
            if values
            else "no accepted steps",
        )
    )
    disagreements = [
        step
        for step in receipt.rejected_steps
        if not within_tolerance(step.value, receipt.answer.value)
    ]
    if receipt.rejected_steps:
        checks.append(
            Check(
                "rejected.disagrees",
                bool(disagreements),
                f"{len(disagreements)} of {len(receipt.rejected_steps)} rejected step(s) "
                f"differ from the answer {receipt.answer.value:,.2f}",
            )
        )
    if receipt.rejected_steps or receipt.rulings:
        checks.append(
            Check(
                "rulings",
                bool(receipt.rejected_steps) == bool(receipt.rulings)
                and all(r.critique.strip() for r in receipt.rulings),
                f"{len(receipt.rulings)} ruling(s) explain "
                f"{len(receipt.rejected_steps)} rejected step(s)",
            )
        )
    if receipt.steps:
        checks.append(
            Check(
                "answer",
                within_tolerance(receipt.answer.value, receipt.steps[-1].value),
                f"answer {receipt.answer.value:,.2f} vs evidence {receipt.steps[-1].value:,.2f}",
            )
        )
    return checks
