"""The orchestrator: runs the protocol, records every step, never guesses.

One run = one question. The orchestrator owns sequencing, budgets and the event
log; agents own their own reasoning; the protocol owns what is allowed next.
"""

from __future__ import annotations

import calendar
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from .agents import Adjudicator, Agent, Analyst, Planner, Verifier
from .agents.analyst import Proposed
from .agents.planner import is_comparison_question
from .agents.verifier import Challenged
from .budget import Budget, BudgetExceeded
from .config import Settings
from .dataset import Dataset, load_dataset_or_demo
from .events import EventStore
from .integrity import check_integrity
from .intent import UnsupportedQuestion, normalize_question
from .llm.base import ModelGateway
from .llm.openai_compat import OpenAICompatGateway
from .metrics import UnsupportedDataset, custom_metric, definition_for, pack_for
from .models import (
    Artifact,
    Challenge,
    FinalAnswer,
    Plan,
    Proposal,
    Receipt,
    ReceiptStep,
    Ruling,
    RunStatus,
    SubQuestion,
    Verdict,
    canonical_json,
    sha256_text,
)
from .protocol import (
    METHOD_BY_ARTIFACT_KIND,
    ProtocolViolation,
    RunFacts,
    artifact_kind,
    transition,
)
from .receipts import FILTER_KEYS, sql_artifact_content
from .store import RunStore, substantive_events
from .tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from .tools.recompute import recompute_metric
from .tools.registry import Toolbox
from .tools.sql import SQLResult, SQLSandbox


def corrected_proposal(proposal: Proposal, metric: str, artifact_value: float) -> Proposal:
    """The artifact is authoritative; the claim is rewritten in the metric's own terms."""
    from .metrics import metric_label
    from .tools.recompute import format_value

    return proposal.model_copy(
        update={
            "value": artifact_value,
            "claim": (
                f"{metric_label(metric)} is "
                f"{format_value(metric, artifact_value, with_unit=False)}"
            ),
        }
    )


@dataclass
class RunOutcome:
    run_id: str
    status: RunStatus
    answer: FinalAnswer | None = None
    receipt: Receipt | None = None


@dataclass
class _Ctx:
    run_id: str
    question: str
    dataset: Dataset
    pace_ms: int = 0
    part: str = ""
    reconciliation_reason: str = ""
    oracle_reason: str = ""
    tolerance: TolerancePolicy = field(default_factory=lambda: DEFAULT_TOLERANCE)
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class _Deps:
    planner: Planner
    analyst: Analyst
    verifier: Verifier
    adjudicator: Adjudicator
    toolbox: Toolbox
    budget: Budget


@dataclass
class _AttemptResult:
    kind: Literal["accepted", "retry", "escalated"]
    proposal: Proposal | None = None
    challenge: Challenge | None = None
    sql_sha: str = ""
    recompute_sha: str = ""
    critique: str | None = None
    ruling: Any = None
    extra: dict[str, Any] = field(default_factory=dict)


class Orchestrator:
    def __init__(
        self,
        settings: Settings,
        events: EventStore,
        runs: RunStore,
        warehouse: Any = None,
    ) -> None:
        self.settings = settings
        self.events = events
        self.runs = runs
        self.warehouse = warehouse
        self._env_oracle_dataset = settings.load_oracle()
        self._env_oracle_db = settings.load_oracle_db()
        self.oracle_dataset = self._env_oracle_dataset
        self.oracle_db = self._env_oracle_db
        self._runtime_require_oracle = False
        from .metric_contracts import load_configured_contracts

        load_configured_contracts(settings)

    # -- setup -----------------------------------------------------------------
    def _gateway(self) -> ModelGateway | None:
        if not self.settings.online_model:
            return None
        return OpenAICompatGateway(
            self.settings.model_base_url,
            self.settings.model_api_key,
            self.settings.model_name,
            timeout_s=self.settings.model_timeout_s,
            model_api=self.settings.model_api,
        )

    def _settings_for(self, dataset: Dataset) -> Settings:
        """Bind the automatic DuckDB cache to this dataset, never another one."""
        if (
            self.settings.duckdb_path
            or self.settings.postgres_dsn
            or not self.settings.auto_duckdb
        ):
            return self.settings
        return self.settings.ensure_duckdb(dataset)

    def _deps(self, ctx: _Ctx, budget: Budget) -> _Deps:
        gateway = self._gateway()
        run_settings = self._settings_for(ctx.dataset)
        sql_backend: Any
        if run_settings.postgres_dsn:
            sql_backend = run_settings.postgres_backend()
        elif run_settings.duckdb_path:
            from .duckdb_backend import DuckDBBackend

            sql_backend = DuckDBBackend(
                run_settings.duckdb_path,
                row_limit=run_settings.sql_row_limit,
                time_limit_s=run_settings.sql_time_limit_s,
            )
        else:
            sql_backend = SQLSandbox(
                ctx.dataset,
                row_limit=run_settings.sql_row_limit,
                time_limit_s=run_settings.sql_time_limit_s,
            )
        toolbox = Toolbox(
            dataset=ctx.dataset,
            sql=sql_backend,
            budget=budget,
            tolerance=ctx.tolerance,
        )

        def audit(payload: dict[str, Any]) -> None:
            if payload.get("event") == "policy.refusal":
                self._emit(ctx, "policy.refusal", "model", payload)
            elif payload.get("event") == "fallback":
                self._emit(ctx, "model.fallback", "model", payload)
            elif payload.get("event") == "model.retry":
                self._emit(ctx, "model.retry", "model", payload)
            elif payload.get("event") == "model.waiting":
                self._emit(ctx, "model.waiting", "model", payload)
            else:
                self._emit(ctx, "model.called", "model", payload)

        def make(cls: type[Agent]) -> Any:
            return cls(
                gateway,
                budget,
                toolbox,
                audit,
                fallback=self.settings.model_fallback == "policy",
                tolerance=ctx.tolerance,
            )

        return _Deps(
            planner=make(Planner),
            analyst=make(Analyst),
            verifier=make(Verifier),
            adjudicator=make(Adjudicator),
            toolbox=toolbox,
            budget=budget,
        )

    def config_for(self, dataset: Dataset) -> dict[str, Any]:
        """The run configuration stored with the record (also used by the API)."""
        return {
            "dataset_sha256": dataset.sha256(),
            "model": (
                self.settings.model_name if self.settings.online_model else "offline-policy"
            ),
            "max_retries": self.settings.max_retries,
            "tolerance": self.settings.tolerance_policy().to_dict(),
        }

    # -- recording -------------------------------------------------------------
    def _emit(
        self, ctx: _Ctx, type_: str, actor: str, payload: dict[str, Any] | None = None
    ) -> None:
        self.events.append(ctx.run_id, type_, actor, payload)
        if ctx.pace_ms:
            time.sleep(ctx.pace_ms / 1000)

    def _transition(self, ctx: _Ctx, facts: RunFacts, target: RunStatus) -> RunStatus:
        current = facts.history[-1] if facts.history else RunStatus.CREATED
        new = transition(current, target, facts)
        facts.history.append(new)
        self._emit(ctx, "run.status", "protocol", {"status": new.value})
        self.runs.set_status(ctx.run_id, new)
        return new

    def _artifact(self, ctx: _Ctx, kind: str, content: dict[str, Any]) -> Artifact:
        if kind in METHOD_BY_ARTIFACT_KIND:
            observed = artifact_kind(content)
            if observed != kind:
                raise ProtocolViolation(
                    f"artifact kind {kind!r} does not match its content ({observed!r})"
                )
        digest = sha256_text(canonical_json(content))
        artifact = Artifact(
            id=f"art_{digest[:12]}",
            run_id=ctx.run_id,
            kind=kind,  # type: ignore[arg-type]
            sha256=digest,
            content=content,
        )
        self.runs.save_artifact(artifact)
        return artifact

    # -- public API ------------------------------------------------------------
    def _refresh_runtime_oracle(self) -> None:
        """Apply a runtime operator oracle selection before a run starts.

        A runtime selection replaces the environment oracle. If its dataset is no
        longer available the oracle becomes None while the requirement stays on, so
        the run escalates instead of silently certifying without an oracle.
        """
        from .oracle_config import load_oracle_config

        config = load_oracle_config(self.settings.workspace_data_dir)
        if config is None:
            self.oracle_dataset = self._env_oracle_dataset
            self.oracle_db = self._env_oracle_db
            self._runtime_require_oracle = False
            return
        dataset = None
        if self.warehouse is not None:
            try:
                dataset = self.warehouse.get(config["dataset"])
            except Exception:  # noqa: BLE001 - missing oracle is handled as unavailable
                dataset = None
        self.oracle_dataset = dataset
        self.oracle_db = None
        self._runtime_require_oracle = bool(config.get("required", True))

    def _new_run(
        self,
        question: str,
        dataset: Dataset,
        pace_ms: int | None,
        run_id: str | None,
        part: str = "",
        actor: str | None = None,
        tolerance: TolerancePolicy | None = None,
    ) -> _Ctx | RunOutcome:
        self._refresh_runtime_oracle()
        question = normalize_question(question)
        if self.settings.postgres_dsn:
            # Identity and artifact hashes bind to the live PostgreSQL contents;
            # probes and the SQL method still execute pushdown in the database.
            snapshot = self.settings.load_postgres_snapshot()
            if snapshot is not None:
                dataset = snapshot
        ctx = _Ctx(
            run_id=run_id or f"run_{uuid.uuid4().hex[:12]}",
            question=question,
            dataset=dataset,
            pace_ms=self.settings.pace_ms if pace_ms is None else pace_ms,
            part=part,
            tolerance=tolerance or self.settings.tolerance_policy(),
        )
        if self.runs.get_run(ctx.run_id) is None:
            self.runs.create_run(ctx.run_id, question, dataset.name, self.config_for(dataset))
        checks, error = check_integrity(dataset)
        if not error:
            self._archive_snapshot(dataset)
        self._emit(
            ctx,
            "run.created",
            "system",
            {
                **({"actor": self.settings.actor} if self.settings.actor else {}),
                **({"actor": actor} if actor else {}),
                "question": question,
                "dataset": dataset.name,
                "dataset_sha256": dataset.sha256(),
                "integrity_checks": checks,
                "integrity_error": error,
                "model": "online" if self.settings.online_model else "offline-policy",
                "tolerance": ctx.tolerance.to_dict(),
            },
        )
        if error:
            facts = RunFacts(max_retries=self.settings.max_retries, tolerance=ctx.tolerance)
            self._transition(ctx, facts, RunStatus.PLANNING)
            return self._refuse(ctx, facts, error)
        return ctx

    def _archive_snapshot(self, dataset: Dataset) -> None:
        from .snapshots import prune_snapshots, save_snapshot

        try:
            save_snapshot(dataset, self.settings.workspace_data_dir)
            # Never prune a snapshot referenced by a sealed receipt.
            protect = {dataset.sha256()} | self.runs.referenced_dataset_hashes()
            prune_snapshots(self.settings.workspace_data_dir, keep=10, protect=protect)
        except OSError:  # read-only data_dir must not break a run
            pass

    def _open(self, ctx: _Ctx) -> _Deps:
        budget = Budget(
            max_model_calls=self.settings.max_model_calls,
            max_tool_calls=self.settings.max_tool_calls,
            max_tokens=self.settings.max_tokens,
            max_wall_seconds=self.settings.max_wall_seconds,
        )
        return self._deps(ctx, budget)

    def _guarded(
        self, ctx: _Ctx, deps: _Deps, facts: RunFacts, body: Callable[[], RunOutcome]
    ) -> RunOutcome:
        try:
            return body()
        except BudgetExceeded as exc:
            return self._finish_budget(ctx, facts, deps, str(exc))
        except Exception as exc:  # noqa: BLE001 - recorded, then re-raised
            self._emit(
                ctx,
                "run.failed",
                "system",
                {"error": f"{type(exc).__name__}: {exc}"},
            )
            self.runs.set_status(ctx.run_id, RunStatus.FAILED)
            raise
        finally:
            deps.toolbox.sql.close()

    def _execute(self, ctx: _Ctx, deps: _Deps, facts: RunFacts, plan: Plan) -> RunOutcome:
        try:
            pack = pack_for(ctx.dataset.table_names)
        except UnsupportedDataset as exc:
            return self._refuse(ctx, facts, str(exc))
        unsupported = sorted({sq.metric for sq in plan.sub_questions} - set(pack.metrics))
        if unsupported:
            return self._refuse(
                ctx,
                facts,
                f"Unsupported metric(s) {unsupported}; this dataset can verify "
                f"{list(pack.metrics)}.",
            )
        self._emit(ctx, "plan.created", "planner", {"plan": plan.model_dump()})
        self._transition(ctx, facts, RunStatus.PROPOSING)
        return self._drive(ctx, deps, facts, plan, start_attempt=0, critique=None)

    def start_from_warehouse(
        self,
        question: str,
        dataset_name: str,
        pace_ms: int | None = None,
        run_id: str | None = None,
    ) -> RunOutcome:
        """Start a run against the configured warehouse without loading CSVs."""
        dataset = self._dataset_for_run({"dataset": dataset_name})
        return self.start(question, dataset, pace_ms=pace_ms, run_id=run_id)

    def _detect_metric(self, question: str) -> str | None:
        """Detect the metric implied by a question using keyword matching."""
        q = question.lower()
        import re as _re
        # refund_rate
        if _re.search(r"\brefund\s+rate\b", q): return "refund_rate"
        # aov
        if _re.search(r"\baverage\s+order\s+value\b", q) or _re.search(r"\baov\b", q): return "aov"
        # mrr
        if _re.search(r"\bmrr\b", q) or _re.search(r"recurring", q) or _re.search(r"saas", q): return "mrr"
        # live_deals
        if _re.search(r"live.?deal", q) or _re.search(r"deal.?count", q): return "live_deals"
        # order_count
        if _re.search(r"\b(?:how many|number of|count of)\s+orders\b", q) or _re.search(r"\border count\b", q) or _re.search(r"\border were\b", q): return "order_count"
        # revenue
        if _re.search(r"\b(?:net\s+)?(?:revenue|sales)\b", q) or _re.search(r"\bnet\b", q) or _re.search(r"\bsell\b", q) or _re.search(r"\bsold\b", q) or _re.search(r"how much.*?(?:make|made)\b", q) or _re.search(r"how much.*?\bbring(?:s)? in\b", q) or _re.search(r"how much.*?\bbrought in\b", q): return "revenue"
        return None

    def _auto_select_dataset(self, question: str, requested_dataset: str, warehouse) -> tuple[str, dict | None]:
        """Auto-switch dataset if the requested one doesn't support the implied metric.

        Returns (actual_dataset, fallback_info) where fallback_info is None or
        {from, to, reason}.
        """
        from crosscheck.metrics import UnsupportedDataset, pack_for

        implied = self._detect_metric(question)
        if not implied:
            return requested_dataset, None

        # Get all loaded datasets and their metrics
        if warehouse is None:
            # No warehouse available; cannot resolve fallback, keep requested dataset
            return requested_dataset, None
        all_datasets = list(warehouse.list())
        # Build metric -> dataset names map using pack_for (ds.metrics may not exist)
        metric_to_datasets: dict[str, list[str]] = {}
        for ds in all_datasets:
            ds_metrics: list[str]
            try:
                ds_metrics = list(pack_for(ds.tables).metrics)
            except UnsupportedDataset:
                ds_metrics = []
            for m in ds_metrics:
                if m not in metric_to_datasets:
                    metric_to_datasets[m] = []
                metric_to_datasets[m].append(ds.name)

        # If requested dataset supports the metric, keep it
        requested_metrics: list[str] = []
        for ds in all_datasets:
            if ds.name == requested_dataset:
                try:
                    requested_metrics = list(pack_for(ds.tables).metrics)
                except UnsupportedDataset:
                    requested_metrics = []
                break

        if implied in requested_metrics:
            return requested_dataset, None

        # Find exactly one alternate dataset that supports this metric
        alternates = [name for name in metric_to_datasets.get(implied, []) if name != requested_dataset]
        if len(alternates) == 1:
            return alternates[0], {"from": requested_dataset, "to": alternates[0], "reason": f"selected dataset does not support {implied}"}

        # Either zero or multiple alternates - keep requested dataset and let escalation handle it
        return requested_dataset, None

    def start(
        self,
        question: str,
        dataset: Dataset,
        pace_ms: int | None = None,
        run_id: str | None = None,
        _remaining: list[SubQuestion] | None = None,
        actor: str | None = None,
        _tolerance: TolerancePolicy | None = None,
    ) -> RunOutcome:
        # Resolve dataset fallback BEFORE _new_run/_open so the run is created
        # with the correct dataset from the start.
        requested_dataset = dataset.name
        warehouse = self.warehouse
        actual_dataset, fallback_info = self._auto_select_dataset(
            question, requested_dataset, warehouse
        )

        if fallback_info:
            # Load the actual dataset for the fallback target
            ds = self._dataset_for_run({"dataset": actual_dataset})
            if ds is None:
                # Fallback failed; keep original dataset and escalate later
                ds = None
                fallback_info = None
        else:
            ds = dataset

        # Build the run with the (possibly fallback) dataset from the start
        ctx = self._new_run(
            question, dataset, pace_ms, run_id, actor=actor, tolerance=_tolerance
        )
        if isinstance(ctx, RunOutcome):
            return ctx
        deps = self._open(ctx)
        facts = RunFacts(
            max_retries=self.settings.max_retries, tolerance=ctx.tolerance
        )

        def body() -> RunOutcome:
            self._transition(ctx, facts, RunStatus.PLANNING)
            # Automatic dataset fallback: if the selected dataset doesn't support
            # the metric implied by the question, switch to a compatible dataset.
            # Use the dataset passed to start() via closure
            requested_dataset = dataset.name
            # We need warehouse access; get it from config
            warehouse = self.warehouse
            actual_dataset, fallback_info = self._auto_select_dataset(question, requested_dataset, warehouse)
            if fallback_info:
                # Record the fallback as a run-level fact
                self._emit(
                    ctx,
                    "dataset.fallback",
                    "system",
                    fallback_info,
                )
                # Store fallback info in run config for API visibility
                ctx.config["dataset_fallback"] = fallback_info
                # Use the actual dataset for the run
                ds = self._dataset_for_run({"dataset": actual_dataset})
                if ds is None:
                    # Fallback failed, keep original and escalate
                    return self._refuse(ctx, facts, f"Could not resolve dataset fallback for {requested_dataset}")
                # Replace dataset in ctx for the rest of the run
                ctx.dataset = ds
            try:
                plan = deps.planner.plan(question)
            except (UnsupportedQuestion, UnsupportedDataset) as exc:
                return self._refuse(ctx, facts, str(exc))
            if len(plan.sub_questions) != 1:
                if _remaining is None:
                    return self._refuse(
                        ctx,
                        facts,
                        f"This run verifies one sub-question at a time; the plan produced "
                        f"{len(plan.sub_questions)}.",
                    )
                _remaining.extend(plan.sub_questions[1:])
                plan = plan.model_copy(update={"sub_questions": plan.sub_questions[:1]})
                # Part 1's receipt must name the self-contained question it
                # actually verified, including its segment filter.
                ctx.question = plan.sub_questions[0].question
                ctx.part = "1"
            return self._execute(ctx, deps, facts, plan)

        return self._guarded(ctx, deps, facts, body)

    def start_part(
        self,
        sub_question: SubQuestion,
        dataset: Dataset,
        pace_ms: int | None = None,
        run_id: str | None = None,
        part: str = "",
        actor: str | None = None,
    ) -> RunOutcome:
        """Run one already-planned part of a larger question as its own verified run."""
        ctx = self._new_run(sub_question.question, dataset, pace_ms, run_id, part=part, actor=actor)
        if isinstance(ctx, RunOutcome):
            return ctx
        deps = self._open(ctx)
        facts = RunFacts(
            max_retries=self.settings.max_retries, tolerance=ctx.tolerance
        )

        def body() -> RunOutcome:
            self._transition(ctx, facts, RunStatus.PLANNING)
            plan = Plan(
                sub_questions=[sub_question],
                success_criteria=(
                    "The metric must be reproduced by a second, independent method "
                    "before any number is shown."
                ),
            )
            return self._execute(ctx, deps, facts, plan)

        return self._guarded(ctx, deps, facts, body)

    def start_all(
        self,
        question: str,
        dataset: Dataset,
        pace_ms: int | None = None,
        run_id: str | None = None,
        actor: str | None = None,
    ) -> list[RunOutcome]:
        """Answer every part of a plan, one verified run per part, in order.

        The protocol is per-claim: a run ends in ACCEPTED, so parts cannot share one.
        The first part runs in the run created for the question; the rest follow as
        ``{run_id}-p1``, ``{run_id}-p2`` ... A part that cannot be verified escalates
        on its own and does not suppress the others.
        """
        remaining: list[SubQuestion] = []
        first = self.start(
            question,
            dataset,
            pace_ms=pace_ms,
            run_id=run_id,
            _remaining=remaining,
            actor=actor,
        )
        outcomes = [first]
        while remaining:
            part = remaining.pop(0)
            outcomes.append(
                self.start_part(
                    part,
                    dataset,
                    pace_ms=pace_ms,
                    run_id=f"{first.run_id}-p{len(outcomes)}",
                    part=str(len(outcomes) + 1),
                    actor=actor,
                )
            )
        if len(outcomes) == 2 and is_comparison_question(question):
            self._emit_comparison(question, dataset, outcomes)
        elif len(outcomes) == 12:
            self._emit_series(question, dataset, outcomes)
        else:
            self._emit_ranking(question, dataset, outcomes)
        return outcomes

    @staticmethod
    def _precise_value(outcome: RunOutcome) -> float:
        """Underlying unrounded value from the recompute evidence, when available.

        Answers are sealed at display precision (e.g. 3.72%), but relative changes
        should not compound that display rounding when exact totals exist.
        """
        if outcome.answer is None:
            return 0.0
        value = float(outcome.answer.value)
        receipt = outcome.receipt
        if receipt is None:
            return value
        detail = next(
            (step.detail for step in receipt.steps if step.method == "recompute"), None
        )
        if not detail:
            return value
        try:
            if receipt.metric == "refund_rate":
                items = float(detail.get("items_total", 0.0))
                return float(detail.get("refunds_total", 0.0)) / items * 100 if items else 0.0
            if receipt.metric == "aov":
                orders = float(detail.get("orders_matched", 0))
                return float(detail.get("net_total", 0.0)) / orders if orders else 0.0
            if receipt.metric == "revenue":
                return float(detail.get("net_total", value))
            if receipt.metric == "order_count":
                return float(detail.get("orders_matched", value))
        except (TypeError, ValueError):
            return value
        return value

    def _emit_series(
        self, question: str, dataset: Dataset, outcomes: list[RunOutcome]
    ) -> None:
        """Link all twelve receipts before publishing the January-to-December change."""
        plan = self._plan_from(self.events.read(outcomes[0].run_id))
        if not plan:
            return
        match = re.search(r"\[series months=(20\d\d)\]$", plan.success_criteria)
        if not match:
            return
        year = int(match.group(1))
        points: list[dict[str, Any]] = []
        for month, outcome in enumerate(outcomes, 1):
            if outcome.answer is None or outcome.receipt is None:
                return
            points.append({
                "label": f"{calendar.month_name[month]} {year}",
                "month": f"{year}-{month:02d}",
                "run_id": outcome.run_id,
                "value": outcome.answer.value,
                "receipt_hash": outcome.receipt.receipt_hash,
            })
        first, last = points[0]["value"], points[-1]["value"]
        precise_first = self._precise_value(outcomes[0])
        precise_last = self._precise_value(outcomes[-1])
        change = round(last - first, 2)
        ctx = _Ctx(run_id=outcomes[0].run_id, question=question, dataset=dataset)
        self._emit(ctx, "series.computed", "protocol", {
            "frequency": "month", "year": year, "metric": plan.sub_questions[0].metric,
            "unit": outcomes[0].answer.unit if outcomes[0].answer else "",
            "points": points, "first": first, "last": last, "change": change,
            "pct_change": (
                round((precise_last - precise_first) / precise_first * 100, 4)
                if precise_first
                else None
            ),
            "direction": "up" if change > 0 else "down" if change < 0 else "flat",
        })

    def _emit_comparison(
        self, question: str, dataset: Dataset, outcomes: list[RunOutcome]
    ) -> None:
        """Publish a change only when both parts have their own verified receipt."""
        plan = self._plan_from(self.events.read(outcomes[0].run_id))
        criteria = plan.success_criteria if plan else ""
        match = re.search(r"\[compare periods=(Q[1-4] \d{4})->(Q[1-4] \d{4})\]", criteria)
        if match is None:
            match = re.search(r"\[compare entities=(\w+)->(\w+)\]", criteria)
        if match is None:
            return
        labels = list(match.groups())
        parts = []
        values = []
        for outcome, label in zip(outcomes, labels, strict=True):
            if outcome.answer is None or outcome.receipt is None:
                return
            values.append(outcome.answer.value)
            parts.append({
                "run_id": outcome.run_id,
                "label": label,
                "value": outcome.answer.value,
                "receipt_hash": outcome.receipt.receipt_hash,
            })
        a, b = values
        precise_a = self._precise_value(outcomes[0])
        precise_b = self._precise_value(outcomes[1])
        delta = round(b - a, 2)
        ctx = _Ctx(run_id=outcomes[0].run_id, question=question, dataset=dataset)
        self._emit(ctx, "comparison.computed", "protocol", {
            "labels": labels, "values": values, "delta": delta,
            "unit": outcomes[0].answer.unit if outcomes[0].answer else "",
            "pct_change": (
                round((precise_b - precise_a) / precise_a * 100, 4)
                if precise_a
                else None
            ),
            "parts": parts,
        })

    def _emit_ranking(
        self, question: str, dataset: Dataset, outcomes: list[RunOutcome]
    ) -> None:
        """Record a verifiable ranking over accepted multi-part results, if requested."""
        if len(outcomes) < 2:
            return
        plan = self._plan_from(self.events.read(outcomes[0].run_id))
        criteria = plan.success_criteria if plan else ""
        match = re.search(r"\[rank=(highest|lowest), dimension=(segment|region|status)\]", criteria)
        if match is None:
            return
        dimension = match.group(2)
        rows: list[dict[str, Any]] = []
        for outcome in outcomes:
            if outcome.answer is None or outcome.receipt is None:
                return  # never rank incomplete or escalated parts
            label = outcome.receipt.filters.get(dimension, outcome.run_id)
            rows.append(
                {
                    "run_id": outcome.run_id,
                    "label": label,
                    "value": outcome.answer.value,
                    "receipt_hash": outcome.receipt.receipt_hash,
                }
            )
        direction = match.group(1)
        rows.sort(key=lambda row: row["value"], reverse=direction == "highest")
        ctx = _Ctx(run_id=outcomes[0].run_id, question=question, dataset=dataset)
        self._emit(
            ctx,
            "ranking.computed",
            "protocol",
            {"direction": direction, "dimension": dimension,
             "unit": outcomes[0].answer.unit if outcomes[0].answer else "",
             "ranking": rows},
        )

    def resume(self, run_id: str, actor: str | None = None) -> RunOutcome:
        """Continue a crashed run from its event log (replay-based).

        Completed steps are read back from the log instead of being redone; only the
        missing part of the current attempt is executed. Artifacts are content
        addressed, so a redone step produces the same ids.
        """
        run = self.runs.get_run(run_id)
        if run is None:
            raise KeyError(f"unknown run {run_id}")
        self._refresh_runtime_oracle()
        events = self.events.read(run_id)
        if not self.events.verify_chain(run_id):
            self.runs.set_status(run_id, RunStatus.FAILED)
            return RunOutcome(run_id=run_id, status=RunStatus.FAILED)
        facts = RunFacts.from_events(
            events, max_retries=self.settings.max_retries, tolerance=DEFAULT_TOLERANCE
        )
        status = facts.history[-1] if facts.history else RunStatus.CREATED
        if status in {RunStatus.COMPLETED, RunStatus.ESCALATED, RunStatus.FAILED}:
            # A finished run has nothing to redo, but the caller still wants the result.
            return RunOutcome(
                run_id=run_id,
                status=status,
                answer=self.runs.get_answer(run_id),
                receipt=self.runs.get_receipt(run_id),
            )

        question = run["question"]
        dataset = self._dataset_for_run(run)
        try:
            resume_tolerance = self._recorded_tolerance(run)
        except ValueError as exc:
            ctx = _Ctx(
                run_id=run_id,
                question=question,
                dataset=dataset,
                pace_ms=self.settings.pace_ms,
            )
            self._emit(ctx, "run.failed", "system", {"error": str(exc)})
            self.runs.set_status(run_id, RunStatus.FAILED)
            return RunOutcome(run_id=run_id, status=RunStatus.FAILED)
        if not events:
            # The API persisted the record but the worker never began planning.
            # Resume under the persisted policy, not whatever the current env says.
            return self.start(
                question,
                dataset,
                run_id=run_id,
                actor=actor,
                _tolerance=resume_tolerance,
            )
        facts.tolerance = resume_tolerance
        ctx = _Ctx(
            run_id=run_id,
            question=question,
            dataset=dataset,
            pace_ms=self.settings.pace_ms,
            tolerance=resume_tolerance,
        )
        created = next((event for event in events if event.type == "run.created"), None)
        expected_sha = str((created.payload or {}).get("dataset_sha256", "")) if created else ""
        if expected_sha and dataset.sha256() != expected_sha:
            # Never replay a crashed run against different data: its recorded
            # artifacts and receipt would claim the original dataset identity.
            self._emit(
                ctx,
                "run.failed",
                "system",
                {"error": "dataset changed since run.created; refusing to resume"},
            )
            self.runs.set_status(run_id, RunStatus.FAILED)
            return RunOutcome(run_id=run_id, status=RunStatus.FAILED)
        # Legacy interrupted runs may have bound an invalid snapshot before the gate existed.
        _, error = check_integrity(dataset)
        if error:
            if status is RunStatus.ACCEPTED:  # No protocol edge back to escalation.
                self._emit(ctx, "run.failed", "system", {"error": error})
                self.runs.set_status(run_id, RunStatus.FAILED)
                return RunOutcome(run_id=run_id, status=RunStatus.FAILED)
            if status is RunStatus.CREATED:
                self._transition(ctx, facts, RunStatus.PLANNING)
            return self._refuse(ctx, facts, error)
        budget = Budget(
            max_model_calls=self.settings.max_model_calls,
            max_tool_calls=self.settings.max_tool_calls,
            max_tokens=self.settings.max_tokens,
            max_wall_seconds=self.settings.max_wall_seconds,
        )
        deps = self._deps(ctx, budget)
        plan = self._plan_from(events) or deps.planner.plan(question)
        critique = self._last_critique(events)
        self._emit(
            ctx, "run.resumed", "protocol",
            {"from": status.value, **({"actor": actor} if actor else {})},
        )
        try:
            return self._resume_from(ctx, deps, facts, plan, status, critique)
        except BudgetExceeded as exc:
            return self._finish_budget(ctx, facts, deps, str(exc))
        except (ProtocolViolation, Exception) as exc:  # noqa: BLE001
            self._emit(ctx, "run.failed", "system", {"error": f"{type(exc).__name__}: {exc}"})
            self.runs.set_status(run_id, RunStatus.FAILED)
            raise

    @staticmethod
    def _recorded_tolerance(run: dict[str, Any]) -> TolerancePolicy:
        """The tolerance persisted with a run; legacy runs without one use the default."""
        config = run.get("config")
        if not isinstance(config, dict) or "tolerance" not in config:
            return DEFAULT_TOLERANCE
        raw = config["tolerance"]
        if not isinstance(raw, dict):
            raise ValueError(
                "recorded tolerance for resume must be an object, got "
                f"{type(raw).__name__}"
            )
        try:
            return TolerancePolicy.from_dict(raw)
        except ValueError as exc:
            raise ValueError(f"recorded tolerance for resume is invalid: {exc}") from exc

    def _dataset_for_run(self, run: dict[str, Any]) -> Dataset:
        from pathlib import Path

        if self.warehouse is not None:
            try:
                return self.warehouse.get(run["dataset"])
            except Exception:  # noqa: BLE001 - fall back to the configured dataset
                pass

        if self.settings.postgres_dsn:
            snapshot = self.settings.load_postgres_snapshot()
            if snapshot is not None:
                return snapshot
        if self.settings.duckdb_path:
            from .duckdb_backend import DuckDBBackend

            with DuckDBBackend(self.settings.duckdb_path) as backend:
                return backend.snapshot()
        return load_dataset_or_demo(Path(self.settings.dataset_path))

    @staticmethod
    def _plan_from(events: list[Any]) -> Plan | None:
        for event in events:
            if event.type == "plan.created":
                return Plan.model_validate(event.payload["plan"])
        return None

    @staticmethod
    def _last_critique(events: list[Any]) -> str | None:
        for event in reversed(events):
            if event.type in {"retry.requested", "adjudication.ruled"}:
                return str(event.payload.get("critique", "")) or None
        return None

    # -- the loop --------------------------------------------------------------
    def _drive(
        self,
        ctx: _Ctx,
        deps: _Deps,
        facts: RunFacts,
        plan: Plan,
        start_attempt: int,
        critique: str | None,
        rejected: list[_AttemptResult] | None = None,
    ) -> RunOutcome:
        for sub_question in plan.sub_questions:
            attempt = start_attempt
            current_critique = critique
            current_culprit: str | None = None
            rejected = list(rejected or [])
            while True:
                result = self._attempt(
                    ctx, deps, facts, sub_question, attempt, current_critique, current_culprit
                )
                if result.kind == "accepted":
                    return self._finish_accepted(
                        ctx, facts, sub_question, result, attempt, rejected
                    )
                if result.kind == "escalated":
                    return RunOutcome(run_id=ctx.run_id, status=RunStatus.ESCALATED)
                rejected.append(result)
                attempt += 1
                current_critique = result.critique
                current_culprit = (
                    result.ruling.culprit
                    if result.ruling is not None and hasattr(result.ruling, "culprit")
                    else None
                )
        raise ProtocolViolation("plan produced no acceptable sub-question")

    def _resume_from(
        self,
        ctx: _Ctx,
        deps: _Deps,
        facts: RunFacts,
        plan: Plan,
        status: RunStatus,
        critique: str | None,
    ) -> RunOutcome:
        sub_question = plan.sub_questions[0]
        attempt = facts.retries
        events = self.events.read(ctx.run_id)
        # The rejected attempts happened before the crash: rebuild them from the log
        # so the resumed receipt still proves the correction.
        rejected = self._attempts_from(events)

        if status is RunStatus.ACCEPTED:
            # The process died after agreement but before sealing the answer. Rebuild
            # the accepted attempt from the log and re-check the derivation guard
            # before publishing anything.
            result = self._accepted_from(ctx, deps, sub_question, events, attempt)
            if result is None:
                facts.refused = True
                self._transition(ctx, facts, RunStatus.ESCALATED)
                self._emit(
                    ctx,
                    "run.escalated",
                    "protocol",
                    {
                        "reason": (
                            "cannot resume an accepted run: incomplete or inconsistent "
                            "event log"
                        ),
                        "attempts": attempt + 1,
                    },
                )
                return RunOutcome(run_id=ctx.run_id, status=RunStatus.ESCALATED)
            return self._finish_accepted(ctx, facts, sub_question, result, attempt, rejected)

        # If a proposal already exists for this attempt, reuse it instead of asking again.
        if status in {RunStatus.EXECUTING, RunStatus.CHALLENGING, RunStatus.DISPUTED,
                      RunStatus.ADJUDICATING}:
            result = self._continue_attempt(ctx, deps, facts, sub_question, events)
            if result.kind == "accepted":
                return self._finish_accepted(ctx, facts, sub_question, result, attempt, rejected)
            if result.kind == "escalated":
                return RunOutcome(run_id=ctx.run_id, status=RunStatus.ESCALATED)
            rejected.append(result)
            attempt += 1
            critique = result.critique
        return self._drive(
            ctx,
            deps,
            facts,
            plan,
            start_attempt=attempt,
            critique=critique,
            rejected=rejected,
        )

    @staticmethod
    def _zero_population_exists(sub_question: SubQuestion, dataset: Dataset) -> bool:
        """Whether a zero result comes from a non-empty filtered population.

        COUNT(*) and COALESCE return 0 for an empty period, not NULL. A zero is
        only certifiable when the dataset actually has matched rows (e.g. a
        month with orders and no refunds), never for a period with no data.
        """
        metric = sub_question.metric
        filters = dict(sub_question.filters)
        if metric in {
            "revenue",
            "order_count",
            "aov",
            "refund_rate",
            "mrr",
        } or custom_metric(metric) is not None:
            from .tools.recompute import recompute_metric

            if metric == "mrr":
                filters = {k: v for k, v in filters.items() if k in {"segment", "region"}}
            evidence = recompute_metric(dataset, metric=metric, **filters)
            if "orders_matched" in evidence:
                return int(evidence.get("orders_matched") or 0) > 0
            if "accounts_matched" in evidence:
                return int(evidence.get("accounts_matched") or 0) > 0
            if "rows" in evidence:
                return int(evidence.get("rows") or 0) > 0
        return True

    def _accepted_from(
        self,
        ctx: _Ctx,
        deps: _Deps,
        sub_question: SubQuestion,
        events: list[Any],
        attempt: int,
    ) -> _AttemptResult | None:
        """Rebuild an accepted attempt from the log, re-enforcing the invariants."""
        proposal = self._last_proposal(events, attempt)
        challenge = self._last_challenge(events, attempt)
        recorded = self._sql_result_from(events)
        sql_sha = self._last_artifact_sha(events, "sql_result")
        recompute_sha = self._last_artifact_sha(events, "recompute_result")
        if (
            proposal is None
            or challenge is None
            or not challenge.agrees
            or not sql_sha
            or not recompute_sha
            or recorded.scalar() is None
        ):
            return None
        artifact_value = float(recorded.scalar() or 0.0)
        if ctx.tolerance.within_zero(artifact_value) and not self._zero_population_exists(
            sub_question, ctx.dataset
        ):
            return None
        if not ctx.tolerance.within(artifact_value, proposal.value):
            return None
        if not ctx.tolerance.within(challenge.value, proposal.value):
            return None
        if not self._derivation_holds(ctx, deps, sub_question, recorded.sql, artifact_value):
            return None
        return _AttemptResult(
            kind="accepted",
            proposal=proposal,
            challenge=challenge,
            sql_sha=sql_sha,
            recompute_sha=recompute_sha,
        )

    @staticmethod
    def _attempts_from(events: list[Any]) -> list[_AttemptResult]:
        """Rebuild attempts that were rejected before a crash, from the event log."""
        entries: dict[int, dict[str, Any]] = {}
        current: int | None = None
        retried: set[int] = set()
        for event in events:
            p = event.payload
            if event.type == "claim.proposed":
                current = int(p.get("attempt", 0))
                entry = entries.setdefault(current, {})
                entry["proposal"] = Proposal(
                    claim=p["claim"],
                    value=p["value"],
                    unit=p.get("unit", "USD"),
                    sql=p["sql"],
                    reasoning=p.get("reasoning", ""),
                )
            elif current is None:
                continue
            elif event.type == "artifact.created":
                entry = entries[current]
                if p.get("kind") == "sql_result" and "sql_sha" not in entry:
                    entry["sql_sha"] = str(p.get("sha256", ""))
                elif p.get("kind") == "recompute_result":
                    entry["recompute_sha"] = str(p.get("sha256", ""))
            elif event.type == "challenge.issued":
                entries[current]["challenge"] = Challenge(
                    agrees=p["agrees"],
                    value=p["value"],
                    reasoning=p.get("reasoning", ""),
                    detail=p.get("detail", {}),
                )
            elif event.type == "adjudication.ruled":
                entries[current]["ruling"] = Ruling.model_validate(p)
            elif event.type == "retry.requested":
                retried.add(int(p.get("attempt", 0)) - 1)
        return [
            _AttemptResult(
                kind="retry",
                proposal=entry.get("proposal"),
                challenge=entry.get("challenge"),
                sql_sha=entry.get("sql_sha", ""),
                recompute_sha=entry.get("recompute_sha", ""),
                ruling=entry.get("ruling"),
                critique=entry["ruling"].critique if entry.get("ruling") else None,
            )
            for index, entry in sorted(entries.items())
            if index in retried and entry.get("ruling") is not None
        ]

    def _record_challenge(
        self,
        ctx: _Ctx,
        deps: _Deps,
        facts: RunFacts,
        sub_question: SubQuestion,
        proposal: Proposal,
        attempt: int,
    ) -> tuple[Challenge, str]:
        """Run the verifier, record its artifact and claim, and update the facts.

        Shared by the fresh and the resumed attempt so the two paths cannot drift.
        """
        challenged: Challenged = deps.verifier.challenge(sub_question, proposal)
        challenge = challenged.challenge
        recompute_artifact = self._artifact(ctx, "recompute_result", challenged.evidence)
        self._emit(
            ctx,
            "challenge.issued",
            "verifier",
            {
                "agrees": challenge.agrees,
                "value": challenge.value,
                "method": challenge.method,
                "reasoning": challenge.reasoning,
                "detail": challenge.detail,
                "attempt": attempt,
            },
        )
        self._emit(
            ctx,
            "artifact.created",
            "tool:recompute",
            {
                "artifact_id": recompute_artifact.id,
                "role": "challenge",
                "kind": recompute_artifact.kind,
                "sha256": recompute_artifact.sha256,
            },
        )
        self.runs.save_claim(
            f"claim_{ctx.run_id}_{attempt}_verifier",
            ctx.run_id,
            attempt,
            "verifier",
            challenge.method,
            challenge.reasoning,
            recompute_artifact.id,
        )
        facts.challenge_value = challenge.value
        facts.record_artifact("challenge", recompute_artifact.id, recompute_artifact.kind)
        return challenge, recompute_artifact.sha256

    def _attempt(
        self,
        ctx: _Ctx,
        deps: _Deps,
        facts: RunFacts,
        sub_question: SubQuestion,
        attempt: int,
        critique: str | None,
        culprit: str | None = None,
    ) -> _AttemptResult:
        current = facts.history[-1]
        if current is RunStatus.RETRYING:
            self._transition(ctx, facts, RunStatus.PROPOSING)
        elif current is not RunStatus.PROPOSING:
            raise ProtocolViolation(f"attempt from unexpected state {current.value}")

        proposed: Proposed = deps.analyst.propose(sub_question, critique, attempt, culprit)
        scalar = proposed.sql_result.scalar()
        zero_without_data = (
            scalar is not None
            and ctx.tolerance.within_zero(float(scalar or 0.0))
            and not self._zero_population_exists(sub_question, ctx.dataset)
        )
        if scalar is None or zero_without_data:
            # SUM over no matching rows is NULL, not zero; COUNT/COALESCE return 0.
            # Certifying either would answer a question the data cannot answer.
            facts.refused = True
            self._transition(ctx, facts, RunStatus.ESCALATED)
            self._emit(
                ctx,
                "run.escalated",
                "protocol",
                {
                    "reason": (
                        "no data for that question: the query matched no rows, so there is "
                        "no number to verify (a zero would be indistinguishable from no data)."
                    ),
                    "attempts": attempt + 1,
                },
            )
            return _AttemptResult(kind="escalated")
        proposal = proposed.proposal
        artifact_value = float(proposed.sql_result.scalar() or 0.0)
        if not ctx.tolerance.within(artifact_value, proposal.value):
            # "Said vs did" guardrail: the artifact is authoritative, never the model text.
            self._emit(
                ctx,
                "claim.corrected",
                "protocol",
                {"stated": proposal.value, "artifact": artifact_value, "unit": proposal.unit},
            )
            proposal = corrected_proposal(proposal, sub_question.metric, artifact_value)
        sql_content = sql_artifact_content(proposed.sql_result.to_dict())
        sql_artifact = self._artifact(ctx, "sql_result", sql_content)
        self._emit(
            ctx,
            "claim.proposed",
            "analyst",
            {
                "claim": proposal.claim,
                "value": proposal.value,
                "unit": proposal.unit,
                "method": proposal.method,
                "sql": proposal.sql,
                "reasoning": proposal.reasoning,
                "attempt": attempt,
            },
        )
        self._emit(
            ctx,
            "artifact.created",
            "tool:sql",
            {
                "artifact_id": sql_artifact.id,
                "role": "proposal",
                "kind": sql_artifact.kind,
                "sha256": sql_artifact.sha256,
                "row_count": proposed.sql_result.row_count,
                "elapsed_ms": round(proposed.sql_result.elapsed_ms, 2),
            },
        )
        self.runs.save_claim(
            f"claim_{ctx.run_id}_{attempt}_analyst",
            ctx.run_id,
            attempt,
            "analyst",
            proposal.method,
            proposal.claim,
            sql_artifact.id,
        )
        facts.proposal_value = proposal.value
        facts.record_artifact("proposal", sql_artifact.id, sql_artifact.kind)
        self._transition(ctx, facts, RunStatus.EXECUTING)
        self._transition(ctx, facts, RunStatus.CHALLENGING)

        challenge, recompute_sha = self._record_challenge(
            ctx, deps, facts, sub_question, proposal, attempt
        )

        if challenge.agrees:
            if not self._derivation_holds(ctx, deps, sub_question, proposal.sql, artifact_value):
                return self._refuse_derivation(ctx, facts, attempt + 1)
            self._transition(ctx, facts, RunStatus.ACCEPTED)
            self._emit(
                ctx,
                "verdict.rendered",
                "protocol",
                Verdict(
                    kind="ACCEPTED",
                    proposal_value=proposal.value,
                    challenge_value=challenge.value,
                    delta=round(challenge.value - proposal.value, 2),
                    rationale="Two independent methods agree.",
                ).model_dump(),
            )
            self.runs.set_claim_verdict(f"claim_{ctx.run_id}_{attempt}_analyst", "ACCEPTED")
            return _AttemptResult(
                kind="accepted",
                proposal=proposal,
                challenge=challenge,
                sql_sha=sql_artifact.sha256,
                recompute_sha=recompute_sha,
            )

        self._transition(ctx, facts, RunStatus.DISPUTED)
        self._emit(
            ctx,
            "verdict.rendered",
            "protocol",
            Verdict(
                kind="DISPUTED",
                proposal_value=proposal.value,
                challenge_value=challenge.value,
                delta=round(challenge.value - proposal.value, 2),
                rationale="The two methods disagree; adjudication is required.",
            ).model_dump(),
        )
        self.runs.set_claim_verdict(f"claim_{ctx.run_id}_{attempt}_analyst", "DISPUTED")
        self._transition(ctx, facts, RunStatus.ADJUDICATING)
        return self._rule_and_decide(
            ctx,
            deps,
            facts,
            sub_question,
            proposal,
            challenge,
            proposed.sql_result,
            attempt,
            sql_artifact.sha256,
            recompute_sha,
        )

    def _continue_attempt(
        self,
        ctx: _Ctx,
        deps: _Deps,
        facts: RunFacts,
        sub_question: SubQuestion,
        events: list[Any],
    ) -> _AttemptResult:
        """Resume a partially recorded attempt using the event log."""
        attempt = facts.retries
        sql_sha = self._last_artifact_sha(events, "sql_result")
        recompute_sha = self._last_artifact_sha(events, "recompute_result")
        proposal = self._last_proposal(events, attempt)
        if proposal is None:
            raise ProtocolViolation("cannot resume: no recorded proposal for this attempt")
        challenge = self._last_challenge(events, attempt)

        current = facts.history[-1]
        if current is RunStatus.EXECUTING:
            self._transition(ctx, facts, RunStatus.CHALLENGING)
            current = RunStatus.CHALLENGING
        if current is RunStatus.CHALLENGING and challenge is None:
            challenge, recompute_sha = self._record_challenge(
                ctx, deps, facts, sub_question, proposal, attempt
            )

        if challenge is not None and challenge.agrees:
            recorded = self._sql_result_from(events)
            if not self._derivation_holds(
                ctx, deps, sub_question, recorded.sql, float(recorded.scalar() or 0.0)
            ):
                return self._refuse_derivation(ctx, facts, attempt + 1)
            self._transition(ctx, facts, RunStatus.ACCEPTED)
            self._emit(
                ctx,
                "verdict.rendered",
                "protocol",
                Verdict(
                    kind="ACCEPTED",
                    proposal_value=proposal.value,
                    challenge_value=challenge.value,
                    delta=round(challenge.value - proposal.value, 2),
                    rationale="Two independent methods agree (resumed).",
                ).model_dump(),
            )
            return _AttemptResult(
                kind="accepted",
                proposal=proposal,
                challenge=challenge,
                sql_sha=sql_sha,
                recompute_sha=recompute_sha,
            )

        if current is RunStatus.CHALLENGING:
            self._transition(ctx, facts, RunStatus.DISPUTED)
            self._emit(
                ctx,
                "verdict.rendered",
                "protocol",
                Verdict(
                    kind="DISPUTED",
                    proposal_value=proposal.value,
                    challenge_value=challenge.value if challenge else 0.0,
                    delta=round((challenge.value if challenge else 0.0) - proposal.value, 2),
                    rationale="The two methods disagree; adjudication is required (resumed).",
                ).model_dump(),
            )
        if facts.history[-1] is RunStatus.DISPUTED:
            self._transition(ctx, facts, RunStatus.ADJUDICATING)
        return self._rule_and_decide(
            ctx,
            deps,
            facts,
            sub_question,
            proposal,
            challenge or Challenge(agrees=False, value=0.0),
            self._sql_result_from(events),
            attempt,
            sql_sha,
            recompute_sha,
        )

    def _rule_and_decide(
        self,
        ctx: _Ctx,
        deps: _Deps,
        facts: RunFacts,
        sub_question: SubQuestion,
        proposal: Proposal,
        challenge: Challenge,
        sql_result: SQLResult,
        attempt: int,
        sql_sha: str,
        recompute_sha: str,
    ) -> _AttemptResult:
        """Adjudicate a dispute and either escalate or hand back a retry.

        Shared by the fresh and the resumed path, so the two cannot drift.
        """
        ruling = deps.adjudicator.adjudicate(sub_question, proposal, sql_result, challenge)
        self._emit(ctx, "adjudication.ruled", "adjudicator", ruling.model_dump())
        facts.no_actionable_ruling = not ruling.actionable
        if not ruling.actionable or attempt >= self.settings.max_retries:
            self._transition(ctx, facts, RunStatus.ESCALATED)
            self._emit(
                ctx,
                "run.escalated",
                "protocol",
                {"reason": ruling.critique, "attempts": attempt + 1},
            )
            return _AttemptResult(kind="escalated")
        self._transition(ctx, facts, RunStatus.RETRYING)
        self._emit(
            ctx,
            "retry.requested",
            "protocol",
            {"attempt": attempt + 1, "critique": ruling.critique},
        )
        facts.retries += 1
        facts.no_actionable_ruling = False
        return _AttemptResult(
            kind="retry",
            critique=ruling.critique,
            proposal=proposal,
            challenge=challenge,
            sql_sha=sql_sha,
            recompute_sha=recompute_sha,
            ruling=ruling,
        )

    def _sql_result_from(self, events: list[Any]) -> SQLResult:
        """The recorded query result, so a resumed ruling sees the same evidence."""
        for event in reversed(events):
            if event.type == "artifact.created" and event.payload.get("kind") == "sql_result":
                artifact = self.runs.get_artifact(str(event.payload.get("artifact_id", "")))
                if artifact is not None:
                    content = artifact.content
                    return SQLResult(
                        sql=str(content.get("sql", "")),
                        columns=[str(c) for c in content.get("columns", [])],
                        rows=[list(row) for row in content.get("rows", [])],
                        row_count=int(content.get("row_count", 0)),
                        truncated=bool(content.get("truncated", False)),
                        elapsed_ms=float(content.get("elapsed_ms", 0.0)),
                    )
        return SQLResult(sql="", columns=[], rows=[])

    @staticmethod
    def _last_artifact_sha(events: list[Any], kind: str) -> str:
        for event in reversed(events):
            if event.type == "artifact.created" and event.payload.get("kind") == kind:
                return str(event.payload.get("sha256", ""))
        return ""

    @staticmethod
    def _last_proposal(events: list[Any], attempt: int) -> Proposal | None:
        for event in reversed(events):
            if event.type == "claim.proposed" and event.payload.get("attempt") == attempt:
                return Proposal(
                    claim=event.payload["claim"],
                    value=event.payload["value"],
                    unit=event.payload.get("unit", "USD"),
                    sql=event.payload["sql"],
                    reasoning=event.payload.get("reasoning", ""),
                )
        return None

    @staticmethod
    def _last_challenge(events: list[Any], attempt: int) -> Challenge | None:
        for event in reversed(events):
            if event.type == "challenge.issued" and event.payload.get("attempt") == attempt:
                return Challenge(
                    agrees=event.payload["agrees"],
                    value=event.payload["value"],
                    reasoning=event.payload.get("reasoning", ""),
                    detail=event.payload.get("detail", {}),
                )
        return None

    # -- endings ---------------------------------------------------------------
    def _finish_accepted(
        self,
        ctx: _Ctx,
        facts: RunFacts,
        sub_question: SubQuestion,
        result: _AttemptResult,
        attempt: int,
        rejected: list[_AttemptResult] | None = None,
    ) -> RunOutcome:
        assert result.proposal is not None and result.challenge is not None
        proposal, challenge = result.proposal, result.challenge
        from .tools.recompute import format_value

        answer = FinalAnswer(
            value=proposal.value,
            unit=proposal.unit,
            display=format_value(sub_question.metric, proposal.value)
            + (f" (part {ctx.part})" if ctx.part else ""),
            confidence="verified",
            attempts=attempt + 1,
        )
        self._emit(
            ctx, "run.completed", "system", {"answer": answer.model_dump(), "outcome": "verified"}
        )
        # Seal the *actual* execution mode, so a silent policy fallback cannot
        # produce a receipt that implies a model derived the accepted SQL.
        events = self.events.read(ctx.run_id)
        if self.settings.online_model:
            model_mode = (
                "online-fallback"
                if any(event.type == "model.fallback" for event in events)
                else "online"
            )
        else:
            model_mode = "offline-policy"
        from .reconciliation import matching_entry

        applied_control = matching_entry(
            self.settings.reconciliation_totals(),
            ctx.dataset.sha256(),
            sub_question.metric,
            {key: value for key, value in sub_question.filters.items() if key in FILTER_KEYS},
        )
        receipt = Receipt(
            run_id=ctx.run_id,
            question=ctx.question,
            dataset=ctx.dataset.name,
            dataset_sha256=ctx.dataset.sha256(),
            answer=answer,
            steps=[
                ReceiptStep(
                    claim=proposal.claim,
                    method="sql",
                    value=proposal.value,
                    artifact_sha256=result.sql_sha,
                    inputs={"sql": proposal.sql},
                ),
                ReceiptStep(
                    claim=challenge.reasoning,
                    method="recompute",
                    value=challenge.value,
                    artifact_sha256=result.recompute_sha,
                    detail=challenge.detail,
                    inputs={
                        "metric": sub_question.metric,
                        **{
                            k: v
                            for k, v in sub_question.filters.items()
                            if k in {"segment", "start", "end", "status", "region"}
                        },
                    },
                ),
            ],
            rejected_steps=[
                step
                for rejected_attempt in (rejected or [])
                for step in self._rejected_steps(rejected_attempt, sub_question)
            ],
            rulings=[
                rejected_attempt.ruling
                for rejected_attempt in (rejected or [])
                if rejected_attempt.ruling is not None
            ],
            metric=sub_question.metric,
            filters={
                key: value
                for key, value in sub_question.filters.items()
                if key in FILTER_KEYS
            },
            model_mode=model_mode,
            definition=definition_for(sub_question.metric),
            oracle_sha256=(
                self.oracle_dataset.sha256()
                if self.oracle_dataset
                else (self.oracle_db.sha256 if self.oracle_db else "")
            ),
            assurance=(
                "independent-source"
                if (self.oracle_dataset or self.oracle_db)
                else "same-snapshot"
            ),
            external_truth=bool(
                self.oracle_dataset or self.oracle_db or applied_control is not None
            ),
            reconciliation_expected=(
                float(applied_control["expected"]) if applied_control is not None else None
            ),
            tolerance=ctx.tolerance.to_dict(),
            model_derivation=challenge.model_derivation,
            events_hash=sha256_text(
                "".join(e.hash for e in substantive_events(events))
            ),
        ).sealed()
        if self.settings.receipt_key:
            receipt = receipt.signed(self.settings.receipt_key)
        self.runs.save_receipt(receipt)
        self._emit(
            ctx,
            "receipt.issued",
            "system",
            {
                "receipt_hash": receipt.receipt_hash,
                "answer": answer.model_dump(),
                "assurance": receipt.assurance,
                "external_truth": receipt.effective_external_truth,
                "model_mode": receipt.model_mode,
            },
        )
        self._transition(ctx, facts, RunStatus.COMPLETED)
        return RunOutcome(
            run_id=ctx.run_id,
            status=RunStatus.COMPLETED,
            answer=answer,
            receipt=receipt,
        )

    @staticmethod
    def _rejected_steps(result: _AttemptResult, sub_question: SubQuestion) -> list[ReceiptStep]:
        if not (result.sql_sha and result.recompute_sha):
            return []
        assert result.proposal is not None and result.challenge is not None
        return [
            ReceiptStep(
                claim=result.proposal.claim,
                method="sql",
                value=result.proposal.value,
                artifact_sha256=result.sql_sha,
                inputs={"sql": result.proposal.sql},
            ),
            ReceiptStep(
                claim=result.challenge.reasoning,
                method="recompute",
                value=result.challenge.value,
                artifact_sha256=result.recompute_sha,
                detail=result.challenge.detail,
                inputs={
                    "metric": sub_question.metric,
                    **{
                        k: v
                        for k, v in sub_question.filters.items()
                        if k in {"segment", "start", "end", "status", "region"}
                    },
                },
            ),
        ]

    def _derivation_holds(
        self, ctx: _Ctx, deps: _Deps, sub_question: SubQuestion, sql: str, value: float
    ) -> bool:
        """The accepted SQL must track the independent method on challenge copies.

        Agreement on this dataset is not enough: a canned literal or a branch that
        fingerprints the original rows must never produce a verified receipt. The
        fresh attempt and crash-resume paths share this one guard.
        """
        want = dict(sub_question.filters)
        expected = lambda ds: float(  # noqa: E731
            recompute_metric(ds, metric=sub_question.metric, **want)["value"]
        )
        # An externally owned reconciliation total (e.g. a GL extract) vetoes a
        # shared wrong business definition that both methods would otherwise agree on.
        from .reconciliation import matching_entry

        policy = ctx.tolerance
        entries = self.settings.reconciliation_totals()
        entry = matching_entry(entries, ctx.dataset.sha256(), sub_question.metric, want)
        certified = float(entry["expected"]) if entry is not None else None
        if certified is not None and not policy.within(value, certified):
            label = str((entry or {}).get("label") or (entry or {}).get("note") or "").strip()
            synthetic = "synthetic" in (
                label + " " + str((entry or {}).get("note", ""))
            ).lower()
            suffix = (
                "; the demo fixture is synthetic, not a real GL"
                if synthetic
                else (f"; source: {label}" if label else "")
            )
            ctx.reconciliation_reason = (
                f"the answer disagrees with the labelled reconciliation control "
                f"total ({certified:,.2f}){suffix}"
            )
            return False
        if (
            (self.settings.require_oracle or self._runtime_require_oracle)
            and self.oracle_dataset is None
            and self.oracle_db is None
        ):
            ctx.oracle_reason = (
                "an independently extracted oracle dataset is required by policy "
                "(CROSSCHECK_REQUIRE_ORACLE=1)"
            )
            return False
        if self.oracle_db is not None:
            oracle_value = self.oracle_db.value(sub_question.metric, want)
            if oracle_value is None or not policy.within(value, oracle_value):
                ctx.oracle_reason = (
                    f"the answer disagrees with the independent PostgreSQL oracle "
                    f"dataset ({oracle_value})"
                )
                return False
        if self.oracle_dataset is not None:
            oracle_value = float(
                recompute_metric(
                    self.oracle_dataset, metric=sub_question.metric, **want
                )["value"]
            )
            if not policy.within(value, oracle_value):
                ctx.oracle_reason = (
                    f"the answer disagrees with the independently extracted oracle "
                    f"dataset ({oracle_value:,.2f})"
                )
                return False
        kwargs: dict[str, Any] = {}
        if hasattr(deps.toolbox.sql, "recompute_value"):
            kwargs["recompute_spec"] = (sub_question.metric, want)
        return deps.toolbox.sql.derives_value(
            sql, value, expected, tolerance=policy, **kwargs
        )

    def _refuse_derivation(self, ctx: _Ctx, facts: RunFacts, attempts: int) -> _AttemptResult:
        facts.refused = True
        self._transition(ctx, facts, RunStatus.ESCALATED)
        self._emit(
            ctx,
            "run.escalated",
            "protocol",
            {
                "reason": ctx.reconciliation_reason
                or ctx.oracle_reason
                or (
                    "the SQL does not derive the answer from dataset rows "
                    "on challenge copies"
                ),
                "attempts": attempts,
            },
        )
        return _AttemptResult(kind="escalated")

    def _refuse(self, ctx: _Ctx, facts: RunFacts, reason: str) -> RunOutcome:
        """End the run without an answer when the question cannot be verified."""
        facts.refused = True
        self._transition(ctx, facts, RunStatus.ESCALATED)
        self._emit(ctx, "run.escalated", "protocol", {"reason": reason, "attempts": 0})
        return RunOutcome(run_id=ctx.run_id, status=RunStatus.ESCALATED)

    def _finish_budget(
        self, ctx: _Ctx, facts: RunFacts, deps: _Deps, reason: str
    ) -> RunOutcome:
        self._emit(ctx, "budget.exhausted", "protocol", {"reason": reason})
        facts.budget_exhausted = True
        current = facts.history[-1] if facts.history else RunStatus.CREATED
        if current not in {RunStatus.ESCALATED, RunStatus.COMPLETED, RunStatus.FAILED}:
            self._transition(ctx, facts, RunStatus.ESCALATED)
        self._emit(ctx, "run.escalated", "protocol", {"reason": f"budget: {reason}"})
        return RunOutcome(run_id=ctx.run_id, status=RunStatus.ESCALATED)
