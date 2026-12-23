"""Tool registry: agents only touch data through this object."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..budget import Budget
from ..dataset import Dataset
from .recompute import recompute_metric
from .sql import SQLResult, SQLSandbox


@dataclass
class Toolbox:
    dataset: Dataset
    sql: SQLSandbox
    budget: Budget

    def run_sql(self, sql: str) -> SQLResult:
        self.budget.spend_tool()
        if not self.sql.uses_dataset(sql):
            # A query that reads no table can only return a constant: it is not a
            # method, even when the constant happens to be the right number.
            from .sql import SQLError

            raise SQLError("the query does not read any of the dataset's tables")
        return self.sql.execute(sql)

    def recompute(self, **filters: str | None) -> dict[str, Any]:
        self.budget.spend_tool()
        clean = {k: v for k, v in filters.items() if v}
        return recompute_metric(self.dataset, **clean)
