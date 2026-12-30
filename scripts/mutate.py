#!/usr/bin/env python3
# ruff: noqa: E501 - the mutations are literal source snippets
"""Mutation check: does the suite actually defend the protocol and receipt rules?

Each mutation is a small fault injected into a source file. A mutation is *killed*
when the test suite fails with it applied; a *survivor* is a rule no test protects.
The file is always restored, even on error.

    python scripts/mutate.py              # all mutations
    python scripts/mutate.py --only accept

Exit status is 1 if any mutation survives.

Do not run the test suite yourself while this runs: each mutation edits the
working tree briefly (restored afterwards), so a concurrent run can see mutated
source and report a flake. An exclusive lock stops two mutation runs from
interleaving, and originals are saved under .mutation-backup/ so a SIGKILLed run
is restored by the next one.
"""

from __future__ import annotations

import argparse
import atexit
import fcntl
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = ROOT / ".mutation-backup"
LOCK = ROOT / ".mutation-lock"

# (id, file, old text, new text)
MUTATIONS: list[tuple[str, str, str, str]] = [
    # -- protocol: every invariant the state machine promises -----------------
    (
        "accept-needs-both-artifacts",
        "src/crosscheck/protocol.py",
        "if facts.proposal_artifact is None or facts.challenge_artifact is None:\n            raise ProtocolViolation(\"cannot accept without both artifacts\")",
        "if False:\n            raise ProtocolViolation(\"cannot accept without both artifacts\")",
    ),
    (
        "accept-needs-different-methods",
        "src/crosscheck/protocol.py",
        "if facts.proposal_method == facts.challenge_method:\n            raise ProtocolViolation(\"verifier must use a different method than the analyst\")",
        "if False:\n            raise ProtocolViolation(\"verifier must use a different method than the analyst\")",
    ),
    (
        "accept-needs-agreement",
        "src/crosscheck/protocol.py",
        "if not _agree(facts.proposal_value, facts.challenge_value, facts.tolerance):\n            raise ProtocolViolation(\"cannot accept: methods disagree\")",
        "if False:\n            raise ProtocolViolation(\"cannot accept: methods disagree\")",
    ),
    (
        "dispute-needs-disagreement",
        "src/crosscheck/protocol.py",
        "if _agree(facts.proposal_value, facts.challenge_value, facts.tolerance):\n            raise ProtocolViolation(\"cannot dispute: methods already agree\")",
        "if False:\n            raise ProtocolViolation(\"cannot dispute: methods already agree\")",
    ),
    (
        "retry-budget",
        "src/crosscheck/protocol.py",
        "if target is RunStatus.RETRYING and facts.retries >= facts.max_retries:",
        "if target is RunStatus.RETRYING and False:",
    ),
    (
        "escalation-needs-a-reason",
        "src/crosscheck/protocol.py",
        "if not reason:\n            raise ProtocolViolation(\"escalation requires exhaustion or an unactionable ruling\")",
        "if False:\n            raise ProtocolViolation(\"escalation requires exhaustion or an unactionable ruling\")",
    ),
    (
        "complete-only-after-accept",
        "src/crosscheck/protocol.py",
        "if target is RunStatus.COMPLETED and current is not RunStatus.ACCEPTED:",
        "if target is RunStatus.COMPLETED and False:",
    ),
    (
        "method-map-swapped",
        "src/crosscheck/protocol.py",
        'METHOD_BY_ARTIFACT_KIND = {"sql_result": "sql", "recompute_result": "recompute"}',
        'METHOD_BY_ARTIFACT_KIND = {"sql_result": "recompute", "recompute_result": "sql"}',
    ),
    # -- receipts: every check re-verification promises ------------------------
    (
        "receipt-seal",
        "src/crosscheck/receipts.py",
        'Check("seal", receipt.verify_seal(), f"receipt hash {receipt.receipt_hash[:16]}..."),',
        'Check("seal", True, f"receipt hash {receipt.receipt_hash[:16]}..."),',
    ),
    (
        "receipt-dataset",
        "src/crosscheck/receipts.py",
        "dataset.sha256() == receipt.dataset_sha256,",
        "True,",
    ),
    (
        "receipt-step-hash",
        "src/crosscheck/receipts.py",
        "hash_ok = digest == step.artifact_sha256",
        "hash_ok = True",
    ),
    (
        "receipt-step-value",
        "src/crosscheck/receipts.py",
        "policy.within(value, step.value),",
        "True,",
    ),
    (
        "receipt-needs-both-methods",
        "src/crosscheck/receipts.py",
        '{"sql", "recompute"} <= set(methods),',
        "True,",
    ),
    (
        "receipt-agreement",
        "src/crosscheck/receipts.py",
        "len(values) >= 2 and policy.within(max(values), min(values)),",
        "True,",
    ),
    (
        "receipt-rejected-disagrees",
        "src/crosscheck/receipts.py",
        "bool(disagreements),",
        "True,",
    ),
    (
        "receipt-rulings",
        "src/crosscheck/receipts.py",
        "bool(receipt.rejected_steps) == bool(receipt.rulings)\n                and all(r.critique.strip() for r in receipt.rulings),",
        "True,",
    ),
    # -- resume: the correction must survive a crash ------------------------
    (
        "resume-drops-rejected",
        "src/crosscheck/orchestrator.py",
        "        rejected = self._attempts_from(events)",
        "        rejected = []",
    ),
    (
        "resume-drops-rulings",
        "src/crosscheck/orchestrator.py",
        '                ruling=entry.get("ruling"),',
        "                ruling=None,",
    ),
    # -- the no-data guard and intent parsing: never certify a misread question --
    (
        "no-data-guard",
        "src/crosscheck/orchestrator.py",
        "        if scalar is None or zero_without_data:",
        "        if False:",
    ),
    (
        "relative-date-silently-allowed",
        "src/crosscheck/intent.py",
        'last quarter|previous quarter|this quarter|"\n    r"next quarter|',
        '"\n    r"next quarter|',
    ),
    (
        "segment-alias-dropped",
        "src/crosscheck/intent.py",
        "SEGMENT_ALIASES.get(s, (s,))",
        "(s,)",
    ),
    (
        "corrected-claim-hardcoded",
        "src/crosscheck/orchestrator.py",
        '                f"{metric_label(metric)} is "',
        '                "Net revenue is "',
    ),
    (
        "resume-sql-result-ignored",
        "src/crosscheck/orchestrator.py",
        "                if artifact is not None:",
        "                if False:",
    ),
    (
        "multi-part-stops-after-escalation",
        "src/crosscheck/orchestrator.py",
        "        while remaining:\n            part = remaining.pop(0)",
        "        while remaining and outcomes[-1].answer is not None:\n            part = remaining.pop(0)",
    ),
    (
        "multi-part-drops-the-rest",
        "src/crosscheck/orchestrator.py",
        "                _remaining.extend(plan.sub_questions[1:])",
        "                pass  # mutation: only the first part runs",
    ),
    (
        "api-runs-only-the-first-part",
        "src/crosscheck/api/app.py",
        "            return self.orchestrator.start_all(\n                question, dataset, pace_ms=pace_ms, run_id=run_id\n            )",
        "            return [\n                self.orchestrator.start(\n                    question, dataset, pace_ms=pace_ms, run_id=run_id\n                )\n            ]",
    ),
    (
        "adjudicator-trusts-the-verifier",
        "src/crosscheck/agents/adjudicator.py",
        '        row_value = row_own if row_own is not None else detail.get("value")',
        '        row_value = detail.get("value")',
    ),
    (
        "sse-waits-without-a-wakeup",
        "src/crosscheck/events.py",
        "            self._condition.notify_all()",
        "            pass",
    ),
    # -- a status filter applies in both methods ------------------------------
    (
        "status-filter-dropped-from-sql",
        "src/crosscheck/agents/analyst.py",
        '    status = filters.get("status")\n    if status:\n        parts.append(f"{alias}.status = \'{_safe(status)}\'")',
        '    status = filters.get("status")\n    if False:\n        parts.append(f"{alias}.status = \'{_safe(status)}\'")',
    ),
    (
        "status-filter-dropped-from-recompute",
        "src/crosscheck/tools/recompute.py",
        '        if status and order.get("status") != status:',
        "        if False:",
    ),
    (
        "verifier-drops-the-status-filter",
        "src/crosscheck/agents/verifier.py",
        '            status=filters.get("status"),',
        "",
    ),
    (
        "adjudicator-needs-a-multi-refund-order",
        "src/crosscheck/agents/adjudicator.py",
        "            and not self.tolerance.within(proposal.value, challenge.value)",
        "            and multi_refund > 0",
    ),
    (
        "retry-ignores-the-rulings-culprit",
        "src/crosscheck/agents/analyst.py",
        '            culprit == "analyst"',
        "            False",
    ),
    # -- a compound question keeps every named metric -------------------------
    (
        "named-metrics-keeps-only-one",
        "src/crosscheck/intent.py",
        "        return declared",
        "        return declared[:1]",
    ),
    (
        "planner-does-not-split",
        "src/crosscheck/agents/planner.py",
        "        if len(named) > 1:",
        "        if False:",
    ),
    # -- the online path's failure handling -----------------------------------
    (
        "no-model-fallback",
        "src/crosscheck/agents/base.py",
        "        if not self.fallback:\n            return False",
        "        if True:\n            return False",
    ),
    (
        "no-repair-attempt",
        "src/crosscheck/agents/base.py",
        "        for attempt in range(2):",
        "        for attempt in range(1):",
    ),
    (
        "sql-error-not-caught",
        "src/crosscheck/agents/analyst.py",
        "                except (ModelError, AgentError, SQLError) as repair_exc:",
        "                except (ModelError, AgentError) as repair_exc:",
    ),
    (
        "adjudicator-naive-ignores-fan-out",
        "src/crosscheck/agents/adjudicator.py",
        "            repeats = max(1, refund_rows.get(oid, 0))",
        "            repeats = 1",
    ),
    (
        "intent-substitutes-another-metric",
        "src/crosscheck/intent.py",
        '        if asked:\n            raise UnsupportedQuestion(',
        '        if False:\n            raise UnsupportedQuestion(',
    ),
    (
        "intent-drops-a-qualifier",
        "src/crosscheck/intent.py",
        '    r"largest|smallest|top|bottom|excluding|except|only|more than|less than|at least|"',
        '    r""',
    ),
    (
        "ed25519-signature-check-skipped",
        "src/crosscheck/models.py",
        "        if public is not None:\n"
        "            if self.signature_algorithm != \"ed25519\":\n"
        "                return False\n"
        "            try:\n"
        "                public.verify(base64.b64decode(self.signature), self.receipt_hash.encode())",
        "        if public is None:\n"
        "            if self.signature_algorithm != \"ed25519\":\n"
        "                return False\n"
        "            try:\n"
        "                public.verify(base64.b64decode(self.signature), self.receipt_hash.encode())",
    ),
    (
        "monthly-grouping-not-expanded",
        "src/crosscheck/agents/planner.py",
        "        monthly_plan = self._monthly_plan(question)",
        "        monthly_plan = None",
    ),
    (
        "grouping-not-expanded",
        "src/crosscheck/agents/planner.py",
        "        if grouped_plan is not None:",
        "        if False:",
    ),
    (
        "saas-upload-rejected",
        "src/crosscheck/warehouse.py",
        "    if tables & set(SAAS_REQUIRED) and not tables & set(REQUIRED):",
        "    if False:",
    ),
    (
        "gross-revenue-allowed",
        "src/crosscheck/intent.py",
        '    r"gross|profit|margin|"',
        '    r""',
    ),
    (
        "sql-error-not-repaired",
        "src/crosscheck/agents/analyst.py",
        "            except SQLError as exc:\n                # The database's own error is the best critique: give it back once.",
        "            except SQLError as exc:\n                if not self._can_fallback(exc):\n                    raise",
    ),
    (
        "month-or-season-allowed",
        "src/crosscheck/intent.py",
        '    r"december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|"',
        '    r""',
    ),
    (
        "adjudicator-row-level-ignores-dates",
        "src/crosscheck/agents/adjudicator.py",
        '        if filters.get("start"):',
        "        if False:",
    ),
    (
        "duplicate-ids-allowed",
        "src/crosscheck/warehouse.py",
        "        if duplicates:\n            raise DatasetError(\n                f\"{table}.csv has duplicate {column} values (e.g. {duplicates[0]!r}); \"\n                \"every row must be identifiable\"\n            )",
        "        if False:\n            raise DatasetError(\n                f\"{table}.csv has duplicate {column} values (e.g. {duplicates[0]!r}); \"\n                \"every row must be identifiable\"\n            )"
    ),
    (
        "constant-query-allowed",
        "src/crosscheck/tools/registry.py",
        "        if not self.sql.uses_dataset(sql):",
        "        if False:",
    ),
    (
        "remote-dataset-changes-allowed",
        "src/crosscheck/api/middleware.py",
        "                and not self.allow_local_datasets",
        "                and False",
    ),
    (
        "region-dropped-from-sql",
        "src/crosscheck/agents/analyst.py",
        '    region = filters.get("region")\n    if region:\n        parts.append(f"{alias}.region = \'{_safe(region)}\'")',
        '    region = None\n    if region:\n        parts.append(f"{alias}.region = \'{_safe(region)}\'")',
    ),
    (
        "adjudicator-drops-the-region",
        "src/crosscheck/agents/adjudicator.py",
        '            if region and order.get("region") != region:',
        "            if False:",
    ),
    (
        "resumed-retry-drops-its-ruling",
        "src/crosscheck/orchestrator.py",
        "            recompute_sha=recompute_sha,\n            ruling=ruling,\n        )",
        "            recompute_sha=recompute_sha,\n            ruling=None,\n        )",
    ),
    (
        "unknown-region-allowed",
        "src/crosscheck/intent.py",
        "    if OTHER_REGIONS.search(q):",
        "    if False:",
    ),
    (
        "multiple-segments-allowed",
        "src/crosscheck/intent.py",
        "    if len(segments) > 1:",
        "    if False:",
    ),
    (
        "duckdb-source-ignored",
        "src/crosscheck/dataset.py",
        '    if path.suffix.lower() in DUCKDB_SUFFIXES:\n        return Dataset.load_duckdb(path, name=name)',
        "    if False:\n        return Dataset.load_duckdb(path, name=name)",
    ),
    (
        "unknown-filter-word-allowed",
        "src/crosscheck/intent.py",
        "        if word not in _FILTER_WORDS and word not in declared_words and word not in month_words:",
        "        if False:",
    ),
    (
        "append-does-not-retry-a-collision",
        "src/crosscheck/events.py",
        "        # Retry only known transient errors (seq collision / SQLite BUSY-LOCKED),\n        # bounded by both attempts and wall-clock time so permanent DB errors fail fast.\n        deadline = time.monotonic() + 30.0\n        for attempt in range(300):",
        "        # Retry only known transient errors (seq collision / SQLite BUSY-LOCKED),\n        # bounded by both attempts and wall-clock time so permanent DB errors fail fast.\n        deadline = time.monotonic() + 30.0\n        for attempt in range(1):",
    ),
    (
        "entity-id-allowed",
        "src/crosscheck/intent.py",
        "    for match in _ENTITY_ID.finditer(question):",
        "    for match in []:",
    ),
    (
        "yearless-quarter-always-2026",
        "src/crosscheck/agents/planner.py",
        "    return next(iter(years)) if len(years) == 1 else None",
        "    return 2026",
    ),
    # -- the receipt's own binding and data checks ----------------------------
    (
        "receipt-metric-binding-skipped",
        "src/crosscheck/receipts.py",
        "    if receipt.metric:\n        recompute_steps = [step for step in receipt.steps",
        "    if False:\n        recompute_steps = [step for step in receipt.steps",
    ),
    (
        "receipt-sql-needs-no-table",
        "src/crosscheck/receipts.py",
        "            if not sandbox.uses_dataset(sql_text):",
        "            if False:",
    ),
    (
        "grouped-part-question-unbound",
        "src/crosscheck/orchestrator.py",
        "                ctx.question = plan.sub_questions[0].question",
        "                pass",
    ),
    (
        "iso-date-range-ignored",
        "src/crosscheck/intent.py",
        "    if ranges:\n        start, end = ranges[0]",
        "    if False:\n        start, end = ranges[0]",
    ),
    (
        "granularity-silently-allowed",
        "src/crosscheck/intent.py",
        '    r"monthly|annual|yearly|quarterly|weekly|daily|"',
        '    r""',
    ),
    (
        "definition-approval-skipped",
        "src/crosscheck/receipts.py",
        "    approval = approved_definition_check(receipt, approved_definitions)",
        "    approval = None",
    ),
    (
        "receipt-definition-unbound",
        "src/crosscheck/receipts.py",
        '                bool(want_definition) and receipt.definition == want_definition,',
        '                True,',
    ),
    (
        "receipt-provenance-unchecked",
        "src/crosscheck/receipts.py",
        '                receipt.model_mode == expected_mode,',
        '                True,',
    ),
    (
        "online-claims-offline",
        "src/crosscheck/orchestrator.py",
        '                else "online"',
        '                else "offline-policy"',
    ),
    (
        "fallback-claims-online",
        "src/crosscheck/orchestrator.py",
        '                "online-fallback"\n                if any(event.type == "model.fallback" for event in events)',
        '                "online"\n                if any(event.type == "model.fallback" for event in events)',
    ),
    (
        "receipt-question-unbound",
        "src/crosscheck/receipts.py",
        '        checks.append(Check("question.binds-metric", question_ok, question_detail))',
        '        checks.append(Check("question.binds-metric", True, question_detail))',
    ),
    (
        "receipt-sql-needs-derivation",
        "src/crosscheck/receipts.py",
        "                derives = sandbox.derives_value(\n                    sql_text, value, expected, tolerance=policy, **kwargs\n                )",
        "                derives = True",
    ),
    (
        "toolbox-sql-needs-derivation",
        "src/crosscheck/tools/registry.py",
        "        if not self.sql.derives_value(\n            sql, float(scalar), probes=2, tolerance=self.tolerance\n        ):",
        "        if False:",
    ),
    (
        "acceptance-sql-needs-derivation",
        "src/crosscheck/orchestrator.py",
        "        return deps.toolbox.sql.derives_value(\n            sql, value, expected, tolerance=policy, **kwargs\n        )",
        "        return True",
    ),
    (
        "resume-sql-derivation-skipped",
        "src/crosscheck/orchestrator.py",
        "            if not self._derivation_holds(\n                ctx, deps, sub_question, recorded.sql, float(recorded.scalar() or 0.0)\n            ):",
        "            if False:",
    ),
    (
        "assurance-label-not-sealed",
        "src/crosscheck/orchestrator.py",
        "            assurance=(\n                \"independent-source\"\n                if (self.oracle_dataset or self.oracle_db)\n                else \"same-snapshot\"\n            ),",
        "            assurance=\"same-snapshot\","
    ),
    (
        "oracle-policy-check-disabled",
        "src/crosscheck/receipts.py",
        '    if require_oracle:\n        checks.append(',
        '    if False:\n        checks.append(',
    ),
    (
        "actor-attribution-disabled",
        "src/crosscheck/orchestrator.py",
        '                **({"actor": self.settings.actor} if self.settings.actor else {}),',
        '                ' + ' '.join([]),
    ),
    (
        "ranking-event-not-emitted",
        "src/crosscheck/orchestrator.py",
        '        self._emit_ranking(question, dataset, outcomes)',
        '        pass',
    ),
    (
        "read-only-token-guard-disabled",
        "src/crosscheck/api/middleware.py",
        '                    if not read_only_ok:',
        '                    if False:',
    ),
    (
        "require-oracle-policy-disabled",
        "src/crosscheck/orchestrator.py",
        "        if (\n"
        "            (self.settings.require_oracle or self._runtime_require_oracle)\n"
        "            and self.oracle_dataset is None\n"
        "            and self.oracle_db is None\n"
        "        ):",
        "        if False:"
    ),
    (
        "oracle-source-veto-disabled",
        "src/crosscheck/orchestrator.py",
        '        if self.oracle_dataset is not None:\n            oracle_value = float(',
        '        if False:\n            oracle_value = float(',
    ),
    (
        "external-reconciliation-veto-disabled",
        "src/crosscheck/orchestrator.py",
        "        if certified is not None and not policy.within(value, certified):",
        "        if False:",
    ),
    (
        "execute-raw-unstripped-sql",
        "src/crosscheck/tools/sql.py",
        "            cur = conn.execute(checked)",
        "            cur = conn.execute(sql)",
    ),
    (
        "string-literals-forbidden-keyword",
        "src/crosscheck/tools/sql.py",
        "        if _FORBIDDEN.search(masked):",
        "        if _FORBIDDEN.search(stripped):",
    ),
    (
        "predicate-literals-not-masked",
        "src/crosscheck/tools/sql.py",
        "            _PREDICATE_LITERAL.sub(\n                \" = 0\", _TYPE_SPEC.sub(\"NUMERIC\", _STRING.sub(\"''\", text))\n            ),",
        "            _TYPE_SPEC.sub(\"NUMERIC\", _STRING.sub(\"''\", text)),"
    ),
    (
        "derivation-guard-single-probe",
        "src/crosscheck/tools/sql.py",
        "        expected_fn: Callable[[Dataset], float] | None = None,\n        probes: int = 2,",
        "        expected_fn: Callable[[Dataset], float] | None = None,\n        probes: int = 1,",
    ),
    (
        "scale-factors-not-masked",
        "src/crosscheck/tools/sql.py",
        r'_SCALE_FACTOR = re.compile(r"(?<=[*/])\s*\d{1,4}(?![\w.])")',
        r'_SCALE_FACTOR = re.compile(r"(?!)")',
    ),
    (
        "append-retry-reuses-stale-seq",
        "src/crosscheck/events.py",
        '                    seq = int(row["seq"]) + 1 if row else 1',
        '                    seq = seq + 1',
    ),
    (
        "numeric-string-answer-unchecked",
        "src/crosscheck/tools/sql.py",
        '    if any(\n        abs(float(m.group(1))) >= 10.0 for m in _NUMERIC_STRING.finditer(expr)\n    ):\n        return True',
        '    if False:\n        return True',
    ),
    (
        "perturbed-decimal-fingerprint",
        "src/crosscheck/tools/sql.py",
        'clone[col] = round(float(value) * factor + shift, 2)',
        'clone[col] = round(float(value) * factor + shift, 4)',
    ),
    (
        "scientific-literals-unchecked",
        "src/crosscheck/tools/sql.py",
        "        if _answer_scale_literal(match.group(1)):\n            return True",
        "        if False:\n            return True"
    ),
    (
        "type-specs-masked-incorrectly",
        "src/crosscheck/tools/sql.py",
        "            _PREDICATE_LITERAL.sub(\n                \" = 0\", _TYPE_SPEC.sub(\"NUMERIC\", _STRING.sub(\"''\", text))\n            ),",
        "            _PREDICATE_LITERAL.sub(\" = 0\", _STRING.sub(\"''\", text)),"
    ),
    (
        "literal-decimal-factor-unchecked",
        "src/crosscheck/tools/sql.py",
        "            if _answer_scale_literal(arg):\n                return True",
        "            if False:\n                return True"
    ),
    (
        "snapshot-prune-not-called",
        "src/crosscheck/orchestrator.py",
        "            prune_snapshots(self.settings.workspace_data_dir, keep=10, protect=protect)",
        "            pass",
    ),
    (
        "custom-metric-grounding-disabled",
        "src/crosscheck/agents/adjudicator.py",
        '        if metric not in self.BUILTIN_METRICS and row_own is not None:',
        '        if False:',
    ),
    (
        "literal-case-branch-allowed",
        "src/crosscheck/tools/registry.py",
        "        if has_constant_case_branch(sql):",
        "        if False:",
    ),
    (
        "challenge-id-marker",
        "src/crosscheck/tools/sql.py",
        '                    prefix = re.sub(r"\\d+$", "", str(value)) or "K-"',
        '                    prefix = "~"',
    ),
    (
        "duckdb-pushdown-not-used",
        "src/crosscheck/orchestrator.py",
        "        elif run_settings.duckdb_path:\n            from .duckdb_backend import DuckDBBackend",
        "        elif False:\n            from .duckdb_backend import DuckDBBackend",
    ),
    (
        "adjudicating-can-accept",
        "src/crosscheck/protocol.py",
        "    RunStatus.ADJUDICATING: {RunStatus.RETRYING, RunStatus.ESCALATED},",
        "    RunStatus.ADJUDICATING: {RunStatus.RETRYING, RunStatus.ESCALATED, RunStatus.ACCEPTED},",
    ),
    (
        "cli-run-in-memory-store",
        "src/crosscheck/cli.py",
        "    db_path = _effective_db(args, base)\n    events = EventStore(db_path)\n    runs = RunStore(db_path)\n    orchestrator = Orchestrator(settings, events, runs)",
        "    db_path = _effective_db(args, base)\n    events = EventStore()\n    runs = RunStore()\n    orchestrator = Orchestrator(settings, events, runs)",
    ),
    (
        "api-snapshot-fallback-disabled",
        "src/crosscheck/api/app.py",
        "        except DatasetError as exc:\n            snapshot = load_snapshot(settings.workspace_data_dir, receipt.dataset_sha256)\n            if snapshot is None:",
        "        except DatasetError as exc:\n            snapshot = load_snapshot(settings.workspace_data_dir, receipt.dataset_sha256)\n            if True:",
    ),
    (
        "snapshot-fallback-disabled",
        "src/crosscheck/cli.py",
        "        if snapshot is not None:\n            dataset = snapshot",
        "        if False:\n            dataset = snapshot",
    ),
    (
        "chain-check-skipped-in-receipt",
        "src/crosscheck/receipts.py",
        "        chain_ok = bool(events.verify_chain(receipt.run_id))",
        "        chain_ok = True",
    ),
    (
        "resume-chain-unchecked",
        "src/crosscheck/orchestrator.py",
        "        if not self.events.verify_chain(run_id):",
        "        if False:",
    ),
    (
        "resume-dataset-sha-unchecked",
        "src/crosscheck/orchestrator.py",
        "        if expected_sha and dataset.sha256() != expected_sha:",
        "        if False:",
    ),
    (
        "resume-after-acceptance-unhandled",
        "src/crosscheck/orchestrator.py",
        "        if status is RunStatus.ACCEPTED:",
        "        if False:",
    ),
    (
        "parts-not-exposed",
        "src/crosscheck/api/app.py",
        '            "parts": runs.parts_for(run_id),',
        '            "parts": [],',
    ),
    (
        "metric-contracts-not-loaded",
        "src/crosscheck/orchestrator.py",
        "        load_configured_contracts(settings)",
        "        pass",
    ),
    (
        "online-plan-intent-unchecked",
        "src/crosscheck/agents/planner.py",
        "                    if sq.metric != expected.metric or sq.filters != want_filters:",
        "                    if False:",
    ),
    (
        "null-certified-as-zero",
        "src/crosscheck/receipts.py",
        "            if scalar is None:",
        "            if False:",
    ),
    (
        "stored-receipt-not-checked",
        "src/crosscheck/cli.py",
        "                stored is not None and stored.receipt_hash == receipt.receipt_hash,",
        "                True,",
    ),
    (
        "unconsumed-words-allowed",
        "src/crosscheck/intent.py",
        "        if token in allowed or re.fullmatch(r\"20\\d\\d\", token):\n            continue",
        "        if True:\n            continue",
    ),
    # -- the optional receipt signature --------------------------------------
    (
        "receipt-signing-skipped",
        "src/crosscheck/orchestrator.py",
        "        if self.settings.receipt_key:\n            receipt = receipt.signed(self.settings.receipt_key)",
        "        if False:\n            receipt = receipt.signed(self.settings.receipt_key)",
    ),
    (
        "receipt-signature-always-ok",
        "src/crosscheck/receipts.py",
        "        signed = receipt.verify_signature(key)",
        "        signed = True",
    ),
    # -- dataset paths stay inside their directory, and only real datasets go --
    (
        "dataset-path-containment-removed",
        "src/crosscheck/warehouse.py",
        '''        if not NAME_RE.match(name or ""):
            raise DatasetError(f"invalid dataset name {name!r}")
        path = self._runtime_path(name)
        if path.is_symlink():
            raise DatasetError(f"dataset {name!r} is a symlink; refusing to follow it")
        if path.resolve().parent != self.runtime_dir.resolve():
            raise DatasetError(f"dataset {name!r} escapes the dataset directory")
        return path''',
        '''        return self._runtime_path(name)''',
    ),
    (
        "delete-skips-the-metadata-check",
        "src/crosscheck/warehouse.py",
        '''        path = self._checked_runtime_path(name)
        if not (path / "meta.json").exists():
            return False
        shutil.rmtree(path)''',
        '''        path = self._checked_runtime_path(name)
        shutil.rmtree(path)''',
    ),
    # -- the SQLite source: a .db is a database, wherever it is used ----------
    (
        "warehouse-ignores-sqlite-seed",
        "src/crosscheck/warehouse.py",
        '                elif path.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".duckdb", ".ddb"}:\n                    seeds[path.stem] = path',
        '                elif False:\n                    seeds[path.stem] = path',
    ),
    (
        "loader-treats-db-as-csv",
        "src/crosscheck/dataset.py",
        "    if path.suffix.lower() in SQLITE_SUFFIXES:\n        return Dataset.load_sqlite(path, name=name)",
        "    if False:\n        return Dataset.load_sqlite(path, name=name)",
    ),
    (
        "sqlite-rows-are-tuples",
        "src/crosscheck/dataset.py",
        "        conn.row_factory = sqlite3.Row\n",
        "",
    ),
    # -- auth: the token covers reads, and only the stream may use the query --
    (
        "auth-reads-open",
        "src/crosscheck/api/middleware.py",
        'if path.startswith("/api/") and path not in self.PUBLIC_API and self.api_token:',
        'if path.startswith("/api/") and method in {"POST", "PUT", "PATCH", "DELETE"} and self.api_token:',
    ),
    (
        "auth-query-token-everywhere",
        "src/crosscheck/api/middleware.py",
        'if not supplied and path.startswith("/api/runs/") and path.endswith("/events"):\n                    supplied = request.query_params.get("token", "")',
        'if not supplied:\n                    supplied = request.query_params.get("token", "")',
    ),
    # -- the metric registry: a declaration must reach every consumer -------
    (
        "registry-not-added-to-pack",
        "src/crosscheck/metrics.py",
        "    _CUSTOM[definition.name] = definition\n    _rebuild_packs()",
        "    _CUSTOM[definition.name] = definition",
    ),
    (
        "registry-allows-shadowing",
        "src/crosscheck/metrics.py",
        "    if definition.name in BUILTIN_LABELS or any(\n        definition.name in pack.metrics for pack in PACKS\n    ):",
        "    if False:",
    ),
    (
        "registry-sql-ignored",
        "src/crosscheck/agents/analyst.py",
        "    custom = custom_metric(metric)\n    if custom is not None:\n        return custom.first_pass_sql(filters)",
        "    custom = None\n    if custom is not None:\n        return custom.first_pass_sql(filters)",
    ),
    (
        "registry-independent-ignored",
        "src/crosscheck/tools/recompute.py",
        "    custom = custom_metric(metric)\n    if custom is not None:\n        return custom.independent(",
        "    custom = None\n    if custom is not None:\n        return custom.independent(", 
    ),
    (
        "custom-upload-contract-gate-disabled",
        "src/crosscheck/warehouse.py",
        "    raise DatasetError(\n        \"no metric contract supports these tables; declare one with \"\n        \"CROSSCHECK_METRIC_CONTRACTS (see docs/METRIC_CONTRACTS.md)\"\n    )",
        "    return"
    ),
    (
        "contract-child-join-ignored",
        "src/crosscheck/metric_contracts.py",
        '                if str(row.get(key)) in ids',
        '                if True',
    ),
    (
        "registry-intent-ignored",
        "src/crosscheck/intent.py",
        "    if declared:\n        # An explicitly declared metric keyword takes precedence over a generic",
        "    if False:\n        # An explicitly declared metric keyword takes precedence over a generic",
    ),
    (
        "snapshot-receipt-protection-disabled",
        "src/crosscheck/orchestrator.py",
        "            protect = {dataset.sha256()} | self.runs.referenced_dataset_hashes()",
        "            protect = {dataset.sha256()}",
    ),
    (
        "startup-orphan-recovery-disabled",
        "src/crosscheck/api/app.py",
        "                if record.get(\"status\") not in TERMINAL:\n                    manager.submit_resume(record[\"id\"])",
        "                if False:\n                    manager.submit_resume(record[\"id\"])",
    ),
]


# Equivalent mutants: the rule is already enforced elsewhere, so no test can tell.
EQUIVALENT = {
    "complete-only-after-accept": "ALLOWED only lets ACCEPTED reach COMPLETED",
    "relative-date-silently-allowed": "the bare word 'last' is still blocked by _UNSUPPORTED",
    "month-or-season-allowed": "shorthand month words without a year are still refused by the month-year guard/unconsumed-token check (only the refusal message changes); explicit <month> <year> is handled by _MONTH_YEAR before the guard",
    "entity-id-allowed": "unhandled entity-like tokens are still refused by _check_unconsumed; Q1-Q4 and years remain allowed",
    "intent-drops-a-qualifier": "unrecognised qualifier words are still caught by _check_unconsumed",
    "gross-revenue-allowed": "'gross' is still caught by _check_unconsumed",
    "unknown-region-allowed": "unknown place names are still caught by _check_unconsumed",
    "unknown-filter-word-allowed": "unknown words are still caught by _check_unconsumed",
    "online-plan-intent-unchecked": "the parsed-sub-question equality check above catches the same mismatch",
    "stored-receipt-not-checked": "the events_hash check already fails for a receipt from a different run",
    "named-metrics-keeps-only-one": "declared contract keywords are distinct per metric; no test question names two declared metrics at once",
    "execute-raw-unstripped-sql": "SQLite treats comments as whitespace, so executing the comment-stripped validated statement and the raw statement are semantically identical",
}


def check_catalogue(
    mutations: list[tuple[str, str, str, str]] = MUTATIONS, root: Path = ROOT
) -> list[str]:
    """Every mutation must still match its source exactly once and compile."""
    problems: list[str] = []
    for name, relative, old, new in mutations:
        source = (root / relative).read_text()
        if source.count(old) != 1:
            problems.append(f"{name}: pattern matches {source.count(old)} times in {relative}")
            continue
        try:
            compile(source.replace(old, new), relative, "exec")
        except SyntaxError:
            problems.append(f"{name}: the mutation does not compile")
    return problems


def hold_lock(lock_path: Path = LOCK):
    """One mutation run at a time. The kernel releases it even on SIGKILL."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return None
    return handle


def restore_leftovers(backup_dir: Path = BACKUP_DIR, root: Path = ROOT) -> list[Path]:
    """Put back files an interrupted run left mutated (SIGKILL skips `finally`)."""
    if not backup_dir.exists():
        return []
    restored: list[Path] = []
    for saved in sorted(backup_dir.rglob("*")):
        if not saved.is_file():
            continue
        target = root / saved.relative_to(backup_dir)
        target.write_text(saved.read_text())
        restored.append(target)
        print(f"[restored] {target.relative_to(root)} from an interrupted run")
    shutil.rmtree(backup_dir)
    return restored


def _restore_on_signal(root: Path, backup_dir: Path):
    """Restore in-place mutations on graceful termination (SIGTERM/SIGINT/SIGHUP)."""
    def handle(signum: int, _frame: object) -> None:
        restore_leftovers(backup_dir, root)
        raise SystemExit(128 + signum)

    return handle


def install_restore_handlers(root: Path = ROOT, backup_dir: Path = BACKUP_DIR) -> None:
    """Backstop restoration for both normal exit and signals that Python can trap."""
    atexit.register(restore_leftovers, backup_dir, root)
    handler = _restore_on_signal(root, backup_dir)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, handler)


def run_suite() -> int:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-x",
            "-q",
            "-p",
            "no:cacheprovider",
            # This test inspects the catalogue itself and fails on any source edit,
            # so it cannot be allowed to count as a behavioral mutation kill.
            "--deselect",
            "tests/test_tooling.py::test_the_mutation_catalogue_applies_and_compiles",
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="run mutations whose id contains this")
    parser.add_argument(
        "--shard", default="", help="i/n: run every n-th mutation, offset i (0-based)"
    )
    parser.add_argument(
        "--check", action="store_true", help="only validate that each mutation applies and compiles"
    )
    args = parser.parse_args()

    lock = hold_lock()
    if lock is None:
        print("another mutation run is active; not starting")
        return 2
    install_restore_handlers()
    try:
        return _run(args)
    finally:
        lock.close()


def _run(args: argparse.Namespace) -> int:
    restore_leftovers()
    if args.check:
        problems = check_catalogue()
        for problem in problems:
            print(f"[BROKEN] {problem}")
        print(f"{len(MUTATIONS) - len(problems)}/{len(MUTATIONS)} mutations apply and compile")
        return 1 if problems else 0

    selected = [m for m in MUTATIONS if args.only in m[0]]
    if args.shard:
        index, count = (int(part) for part in args.shard.split("/"))
        selected = [m for position, m in enumerate(selected) if position % count == index]
    if not selected:
        print(f"no mutation matches {args.only!r}")
        return 2

    survivors: list[str] = []
    for name, relative, old, new in selected:
        path = ROOT / relative
        original = path.read_text()
        if original.count(old) != 1:
            print(f"[?] {name}: pattern matched {original.count(old)} times, skipped")
            survivors.append(name)
            continue
        backup = BACKUP_DIR / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_text(original)
        try:
            path.write_text(original.replace(old, new))
            try:
                compile(path.read_text(), str(path), "exec")
            except SyntaxError:
                print(f"[INVALID]  {name}: the mutation does not compile")
                survivors.append(name)
                continue
            code = run_suite()
        finally:
            path.write_text(original)
            backup.unlink(missing_ok=True)
        if code == 0 and name in EQUIVALENT:
            print(f"[equivalent] {name}: {EQUIVALENT[name]}")
        elif code == 0:
            print(f"[SURVIVED] {name}")
            survivors.append(name)
        else:
            print(f"[killed]   {name}")

    killable = len(selected) - len([m for m in selected if m[0] in EQUIVALENT])
    print(f"\n{killable - len(survivors)}/{killable} killable mutations killed")
    return 1 if survivors else 0


if __name__ == "__main__":
    raise SystemExit(main())
