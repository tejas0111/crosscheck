"""An independently sourced PostgreSQL database used as a verification oracle.

`CROSSCHECK_ORACLE_PG_DSN` points at a separately loaded/extracted database
(e.g. a finance-approved ledger extract or warehouse view). Acceptance and
receipt verification require the answer to agree with this database's canonical
row-level recomputation, and the receipt seals its content hash.
"""

from __future__ import annotations


class OracleDB:
    """Read-only independent oracle over a separate PostgreSQL DSN."""

    def __init__(self, dsn: str) -> None:
        from .postgres_backend import PostgresBackend

        self.dsn = dsn
        self.backend = PostgresBackend(dsn)
        self._sha256 = self.backend.snapshot().sha256()

    @property
    def sha256(self) -> str:
        return self._sha256

    def value(self, metric: str, filters: dict[str, str]) -> float | None:
        return self.backend.recompute_value(metric, filters)

    def close(self) -> None:
        self.backend.close()

    def __enter__(self) -> OracleDB:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def load_oracle_db(dsn: str) -> OracleDB | None:
    if not dsn:
        return None
    return OracleDB(dsn)
