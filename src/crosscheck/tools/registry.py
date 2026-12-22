"""Tool registry: agents only touch data through this object."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..budget import Budget
from ..dataset import Dataset
from .recompute import recompute_revenue
from .sql import SQLResult, SQLSandbox


@dataclass
class Toolbox:
    dataset: Dataset
    sql: SQLSandbox
    budget: Budget

    def run_sql(self, sql: str) -> SQLResult:
        self.budget.spend_tool()
        return self.sql.execute(sql)

    def recompute(self, **filters: str | None) -> dict[str, Any]:
        self.budget.spend_tool()
        clean = {k: v for k, v in filters.items() if v}
        return recompute_revenue(self.dataset, **clean)
