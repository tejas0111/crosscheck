"""Materialize a Dataset into a read-only DuckDB warehouse file.

The resulting file has the same canonical dataset identity as the in-memory
Dataset, so receipts produced by the DuckDB pushdown backend bind to the exact
same dataset hash as receipts produced by the SQLite path.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .dataset import Dataset


def _column_type(rows: list[dict[str, Any]], column: str) -> str:
    present = [r.get(column) for r in rows if r.get(column) is not None]
    if present and all(isinstance(v, bool) for v in present):
        return "BOOLEAN"
    if present and all(isinstance(v, int) for v in present):
        return "BIGINT"
    if present and all(isinstance(v, (int, float)) for v in present):
        return "DOUBLE"
    return "VARCHAR"


def write_duckdb(dataset: Dataset, path: str | Path, batch_size: int = 5000) -> Path:
    """Write all Dataset tables to a DuckDB file, returning its path.

    Uses temporary CSVs and DuckDB's own CSV reader with explicit column types:
    row-by-row parameter inserts take minutes at 50k orders, while CSV loading
    is seconds. The resulting tables preserve the dataset's canonical identity.
    """
    import tempfile

    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("writing DuckDB needs the 'duckdb' dependency") from exc
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    if file.exists():
        file.unlink()
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        dataset.write_csvs(directory)
        conn = duckdb.connect(str(file))
        try:
            for table, rows in dataset.tables.items():
                columns = dataset.columns_for(table)
                types = {c: _column_type(rows, c) for c in columns}
                spec = "{" + ", ".join(
                    f"'{c}': '{types[c]}'" for c in columns
                ) + "}"
                source = str(directory / f"{table}.csv")
                conn.execute(
                    f'CREATE TABLE "{table}" AS '
                    f"SELECT * FROM read_csv(?, header=true, columns={spec})",
                    [source],
                )
        finally:
            conn.close()
    return file
