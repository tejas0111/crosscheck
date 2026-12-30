"""Tool registry: agents only touch data through this object."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..budget import Budget
from ..dataset import Dataset
from ..tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from .recompute import recompute_metric
from .sql import SQLResult, has_constant_case_branch


@dataclass
class Toolbox:
    dataset: Dataset
    sql: Any  # SQLSandbox (in-memory SQLite) or DuckDBBackend (pushdown)
    budget: Budget
    tolerance: TolerancePolicy = field(default_factory=lambda: DEFAULT_TOLERANCE)

    def run_sql(self, sql: str) -> SQLResult:
        self.budget.spend_tool()
        from .sql import SQLError

        if not self.sql.uses_dataset(sql):
            # A query that reads no table can only return a constant: it is not a
            # method, even when the constant happens to be the right number.
            raise SQLError("the query does not read any of the dataset's tables")
        if has_constant_case_branch(sql):
            # A CASE that returns a literal can memorize the answer on the original
            # rows and derive it only on challenge copies.
            raise SQLError("the query contains a numeric-literal CASE branch")
        result = self.sql.execute(sql)
        scalar = result.scalar()
        if scalar is None:
            # NULL is handled downstream as "no data", never as a derived zero.
            return result
        # Two independent value-moves probes reject constants and single-probe
        # fingerprinting early; acceptance and receipt verification additionally
        # bind the answer to the independent method on fresh challenge copies.
        if not self.sql.derives_value(
            sql, float(scalar), probes=2, tolerance=self.tolerance
        ):
            # Naming a table is not enough: the value must move with the rows.
            # A disputed (deliberately naive) query is still allowed to run and be
            # challenged; binding to the independent derivation happens on acceptance.
            raise SQLError("the query's value does not depend on the dataset rows")
        return result

    def recompute(self, **filters: str | None) -> dict[str, Any]:
        self.budget.spend_tool()
        clean = {k: v for k, v in filters.items() if v}
        return recompute_metric(self.dataset, **clean)
