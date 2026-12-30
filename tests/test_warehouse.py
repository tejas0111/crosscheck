"""The dataset registry: untrusted uploads are validated before they are stored.

These are direct unit tests of the validation branches - the API tests only reach a
few of them - because this module is the boundary for user-supplied files.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from crosscheck.dataset import demo_dataset
from crosscheck.warehouse import DatasetError, Warehouse, validate_name


@pytest.fixture()
def warehouse(tmp_path) -> Warehouse:
    return Warehouse(Path("data/demo"), tmp_path / "datasets")


def csv_files() -> dict[str, bytes]:
    files = {}
    for table, rows in demo_dataset().tables.items():
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        files[f"{table}.csv"] = buffer.getvalue().encode()
    return files


def replace_column(
    files: dict[str, bytes], table: str, column: str, value: str
) -> dict[str, bytes]:
    rows = list(csv.DictReader(io.StringIO(files[f"{table}.csv"].decode())))
    rows[0][column] = value
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return {**files, f"{table}.csv": buffer.getvalue().encode()}


# -- names ---------------------------------------------------------------------


@pytest.mark.parametrize("name", ["demo", "No Spaces", "x", "-leading", "ümlaut", "a" * 60])
def test_bad_names_are_rejected(name):
    with pytest.raises(DatasetError):
        validate_name(name)


@pytest.mark.parametrize("name", ["my-data", "team_1", "ab", "x" * 41])
def test_good_names_are_accepted(name):
    assert validate_name(name) == name


# -- upload validation ---------------------------------------------------------


def test_upload_with_no_files(warehouse):
    with pytest.raises(DatasetError, match="no CSV"):
        warehouse.save_upload("empty", {})


def test_upload_size_cap(warehouse, monkeypatch):
    monkeypatch.setattr("crosscheck.warehouse.MAX_UPLOAD_BYTES", 10)
    with pytest.raises(DatasetError, match="limit"):
        warehouse.save_upload("big", {"orders.csv": b"order_id\n" + b"x" * 40})


def test_upload_must_be_utf8(warehouse):
    with pytest.raises(DatasetError, match="UTF-8"):
        warehouse.save_upload("binary", {"orders.csv": b"\xff\xfe\x00\x00"})


def test_upload_row_cap(warehouse, monkeypatch):
    monkeypatch.setattr("crosscheck.warehouse.MAX_ROWS_PER_TABLE", 2)
    with pytest.raises(DatasetError, match="more than 2"):
        warehouse.save_upload("huge", csv_files())


def test_upload_missing_table(warehouse):
    files = csv_files()
    del files["order_items.csv"]
    with pytest.raises(DatasetError, match="missing order_items.csv"):
        warehouse.save_upload("partial", files)


def test_upload_missing_column(warehouse):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=["order_id", "created_at"])
    writer.writeheader()
    writer.writerow({"order_id": "O-1", "created_at": "2026-07-01"})
    files = {**csv_files(), "orders.csv": buffer.getvalue().encode()}
    with pytest.raises(DatasetError, match="missing the column 'segment'"):
        warehouse.save_upload("columns", files)


def test_upload_non_numeric_value_names_the_row_and_column(warehouse):
    files = replace_column(csv_files(), "order_items", "unit_price", "not-a-number")
    with pytest.raises(DatasetError, match="order_items.csv row 2: 'unit_price'"):
        warehouse.save_upload("numeric", files)


@pytest.mark.parametrize("bad", ["", "nan", "NaN", "inf", "-Infinity"])
def test_upload_rejects_missing_or_non_finite_numeric_values(warehouse, bad):
    files = replace_column(csv_files(), "order_items", "unit_price", bad)
    with pytest.raises(DatasetError, match="must be a finite number"):
        warehouse.save_upload("numeric", files)


def test_csv_coercion_keeps_non_finite_tokens_as_text():
    from crosscheck.dataset import _coerce

    assert _coerce({"a": "nan", "b": "Infinity", "c": "1.5"}) == {
        "a": "nan",
        "b": "Infinity",
        "c": 1.5,
    }


def test_upload_bad_date(warehouse):
    files = replace_column(csv_files(), "orders", "created_at", "07/01/2026")
    with pytest.raises(DatasetError, match="created_at' must be YYYY-MM-DD"):
        warehouse.save_upload("dates", files)


def test_upload_empty_orders(warehouse):
    files = csv_files()
    header = files["orders.csv"].decode().splitlines()[0]
    with pytest.raises(DatasetError, match="orders.csv has no rows"):
        warehouse.save_upload("no-orders", {**files, "orders.csv": (header + "\n").encode()})


# -- lifecycle -----------------------------------------------------------------


def test_upload_roundtrip_replaces_and_deletes(warehouse):
    info = warehouse.save_upload("team-data", csv_files())
    assert info.name == "team-data" and info.source == "upload"
    first = warehouse.get("team-data")
    assert first.sha256() == info.sha256

    # a leftover staging directory must not break a re-upload
    (warehouse.runtime_dir / ".team-data.tmp").mkdir(parents=True)
    files = replace_column(csv_files(), "order_items", "qty", "1")
    second = warehouse.save_upload("team-data", files)
    assert second.sha256 != info.sha256
    assert warehouse.get("team-data").sha256() == second.sha256

    assert warehouse.delete("team-data") is True
    assert warehouse.delete("team-data") is False
    with pytest.raises(DatasetError, match="unknown dataset"):
        warehouse.get("team-data")


def test_seed_dataset_is_protected(warehouse):
    with pytest.raises(DatasetError, match="cannot be deleted"):
        warehouse.delete("demo")
    assert warehouse.exists("demo")


def test_list_ignores_unrelated_directories(warehouse):
    warehouse.runtime_dir.mkdir(parents=True, exist_ok=True)
    (warehouse.runtime_dir / "not-a-dataset").mkdir()
    names = [info.name for info in warehouse.list()]
    assert "demo" in names
    assert "not-a-dataset" not in names


def test_default_falls_back_to_generated_demo_data(tmp_path):
    empty = Warehouse(tmp_path / "missing", tmp_path / "datasets")
    assert set(empty.default().tables) == {"orders", "order_items", "refunds"}


def test_empty_refunds_table_is_still_queryable(warehouse):
    """A valid dataset may have no refunds; the table must exist (empty) for SQL."""
    from crosscheck.tools.sql import SQLSandbox

    files = csv_files()
    header = files["refunds.csv"].decode().splitlines()[0]
    warehouse.save_upload("no-refunds", {**files, "refunds.csv": (header + "\n").encode()})
    dataset = warehouse.get("no-refunds")
    assert dataset.table("refunds") == []
    result = SQLSandbox(dataset).execute("SELECT COUNT(*) FROM refunds")
    assert result.scalar() == 0


def _write_sqlite(path: Path) -> None:
    import sqlite3

    source = demo_dataset()
    conn = sqlite3.connect(path)
    try:
        for table, rows in source.tables.items():
            columns = source.columns_for(table)
            conn.execute(f'CREATE TABLE "{table}" ({", ".join(columns)})')
            placeholders = ", ".join("?" for _ in columns)
            conn.executemany(
                f'INSERT INTO "{table}" VALUES ({placeholders})',
                [tuple(row[c] for c in columns) for row in rows],
            )
        conn.commit()
    finally:
        conn.close()


def test_a_dataset_can_be_read_from_a_sqlite_database(tmp_path):
    from crosscheck.dataset import load_dataset

    db = tmp_path / "warehouse.db"
    _write_sqlite(db)
    loaded = load_dataset(db)
    assert loaded.table_names == demo_dataset().table_names
    # Same rows and types -> the same identity as the CSV seed.
    assert loaded.sha256() == demo_dataset().sha256()


def test_the_cli_reads_a_sqlite_dataset(tmp_path):
    from crosscheck.cli import _dataset

    db = tmp_path / "warehouse.db"
    _write_sqlite(db)
    assert _dataset(str(db)).sha256() == demo_dataset().sha256()


def test_a_missing_sqlite_file_fails_loudly(tmp_path):
    from crosscheck.dataset import load_dataset

    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path / "nope.db")


def test_the_warehouse_serves_a_sqlite_seed(tmp_path):
    db = tmp_path / "warehouse.db"
    _write_sqlite(db)
    warehouse = Warehouse(db, tmp_path / "runtime", seed_name="warehouse")
    assert warehouse.exists("warehouse")
    assert warehouse.get("warehouse").sha256() == demo_dataset().sha256()
    assert warehouse.default().sha256() == demo_dataset().sha256()


def test_the_warehouse_finds_a_sibling_sqlite_seed(tmp_path):
    """A .db next to the CSV seed directory is a dataset, not an ignored file."""
    seed = tmp_path / "seed"
    seed.mkdir()
    _write_sqlite(tmp_path / "warehouse.db")
    warehouse = Warehouse(seed, tmp_path / "runtime")
    assert warehouse.exists("warehouse")
    assert warehouse.get("warehouse").sha256() == demo_dataset().sha256()


def test_a_dataset_name_cannot_escape_the_runtime_directory(tmp_path):
    """DELETE /api/datasets/.. must never reach shutil.rmtree on a parent."""
    runtime = tmp_path / "datasets"
    runtime.mkdir()
    precious = tmp_path / "precious"
    precious.mkdir()
    (precious / "keep.txt").write_text("do not delete me")
    warehouse = Warehouse(Path("data/demo"), runtime)

    for name in ("..", "../precious", ".", "a/b", "/etc"):
        with pytest.raises(DatasetError):
            warehouse.delete(name)
        with pytest.raises(DatasetError):
            warehouse.get(name)
    assert (precious / "keep.txt").read_text() == "do not delete me"


def test_delete_only_removes_a_real_stored_dataset(tmp_path):
    runtime = tmp_path / "datasets"
    runtime.mkdir()
    (runtime / "not-a-dataset").mkdir()
    (runtime / "not-a-dataset" / "keep.txt").write_text("x")
    warehouse = Warehouse(Path("data/demo"), runtime)
    assert warehouse.delete("not-a-dataset") is False
    assert (runtime / "not-a-dataset" / "keep.txt").exists()


def test_csv_loading_keeps_leading_zeros_on_identifiers(tmp_path):
    """An id like 007 is an identifier, not the number 7."""
    from crosscheck.dataset import Dataset

    directory = tmp_path / "ds"
    directory.mkdir()
    (directory / "orders.csv").write_text(
        "order_id,segment,created_at\n007,smb,2026-01-01\n", encoding="utf-8"
    )
    dataset = Dataset.load_csvs(directory)
    assert dataset.table("orders")[0]["order_id"] == "007"


def saas_csv_files() -> dict[str, bytes]:
    from crosscheck.dataset import demo_saas_dataset

    files = {}
    for table, rows in demo_saas_dataset().tables.items():
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        files[f"{table}.csv"] = buffer.getvalue().encode()
    return files


def test_a_saas_dataset_can_be_uploaded(warehouse):
    """The SaaS pack exists, so its shape must be an accepted upload too."""
    from crosscheck.dataset import demo_saas_dataset

    info = warehouse.save_upload("saas-upload", saas_csv_files())
    assert info.name == "saas-upload"
    assert "subscriptions" in info.tables
    assert warehouse.get("saas-upload").table_names == demo_saas_dataset().table_names


def test_a_saas_upload_missing_its_history_is_explained(warehouse):
    files = saas_csv_files()
    del files["subscriptions.csv"]
    with pytest.raises(DatasetError, match="missing subscriptions.csv"):
        warehouse.save_upload("saas-upload", files)


def _custom_files() -> dict[str, bytes]:
    return {
        "tickets.csv": (
            b"ticket_id,segment,created_at\n"
            b"T-1,enterprise,2026-07-05\n"
            b"T-2,smb,2026-08-05\n"
        ),
        "ticket_events.csv": (
            b"event_id,ticket_id,kind\n"
            b"E-1,T-1,open\n"
            b"E-2,T-1,close\n"
            b"E-3,T-2,open\n"
        ),
    }


def test_arbitrary_schema_without_a_declared_contract_is_rejected(warehouse):
    with pytest.raises(DatasetError, match="no metric contract"):
        warehouse.save_upload("custom-schema", _custom_files())


def test_a_declared_contract_enables_an_arbitrary_schema_upload(warehouse, tmp_path):
    import json

    from crosscheck.metric_contracts import load_contracts
    from crosscheck.metrics import unregister_metric

    contract = {
        "metrics": [
            {
                "name": "events_logged",
                "label": "Events logged",
                "unit": "events",
                "requires": ["tickets", "ticket_events"],
                "filter_table": "tickets",
                "first_pass_sql": "SELECT COUNT(*) AS value FROM ticket_events",
                "verified_sql": (
                    "SELECT COUNT(*) AS value FROM ticket_events e "
                    "JOIN tickets ON tickets.ticket_id = e.ticket_id WHERE {filters}"
                ),
                "independent": {
                    "table": "ticket_events",
                    "join_key": "ticket_id",
                    "op": "count",
                },
                "keywords": ["events logged"],
            }
        ]
    }
    path = tmp_path / "events.json"
    path.write_text(json.dumps(contract))
    load_contracts(path)
    try:
        info = warehouse.save_upload("custom-schema", _custom_files())
        assert set(info.tables) == {"tickets", "ticket_events"}
        dataset = warehouse.get("custom-schema")
        assert len(dataset.table("ticket_events")) == 3
    finally:
        unregister_metric("events_logged")


def _duplicate_first_row(files: dict[str, bytes], table: str) -> dict[str, bytes]:
    rows = list(csv.DictReader(io.StringIO(files[f"{table}.csv"].decode())))
    rows.append(dict(rows[0]))
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return {**files, f"{table}.csv": buffer.getvalue().encode()}


@pytest.mark.parametrize("table", ["orders", "order_items", "refunds"])
def test_a_warehouse_upload_with_duplicate_ids_is_rejected(warehouse, table):
    with pytest.raises(DatasetError, match="duplicate"):
        warehouse.save_upload("dup", _duplicate_first_row(csv_files(), table))


@pytest.mark.parametrize("table", ["accounts", "subscriptions"])
def test_a_saas_upload_with_duplicate_ids_is_rejected(warehouse, table):
    with pytest.raises(DatasetError, match="duplicate"):
        warehouse.save_upload("dup", _duplicate_first_row(saas_csv_files(), table))


def _write_duckdb(path: Path) -> None:
    duckdb = pytest.importorskip("duckdb")
    source = demo_dataset()
    conn = duckdb.connect(str(path))
    try:
        for table, rows in source.tables.items():
            columns = source.columns_for(table)
            typed = []
            for column in columns:
                values = [row.get(column) for row in rows]
                if values and all(isinstance(v, int) for v in values):
                    typed.append(f'"{column}" BIGINT')
                elif values and all(isinstance(v, (int, float)) for v in values):
                    typed.append(f'"{column}" DOUBLE')
                else:
                    typed.append(f'"{column}" VARCHAR')
            conn.execute(f'CREATE TABLE "{table}" ({", ".join(typed)})')
            placeholders = ", ".join("?" for _ in columns)
            conn.executemany(
                f'INSERT INTO "{table}" VALUES ({placeholders})',
                [tuple(row[c] for c in columns) for row in rows],
            )
    finally:
        conn.close()


def test_a_dataset_can_be_read_from_a_duckdb_database(tmp_path):
    pytest.importorskip("duckdb")
    from crosscheck.dataset import load_dataset

    db = tmp_path / "warehouse.duckdb"
    _write_duckdb(db)
    loaded = load_dataset(db)
    assert loaded.table_names == demo_dataset().table_names
    assert loaded.sha256() == demo_dataset().sha256()


def test_the_warehouse_serves_a_duckdb_seed(tmp_path):
    pytest.importorskip("duckdb")
    db = tmp_path / "warehouse.duckdb"
    _write_duckdb(db)
    warehouse = Warehouse(db, tmp_path / "runtime", seed_name="warehouse")
    assert warehouse.exists("warehouse")
    assert warehouse.get("warehouse").sha256() == demo_dataset().sha256()


def test_the_warehouse_reuses_a_loaded_dataset(warehouse):
    first = warehouse.get("demo")
    second = warehouse.get("demo")
    assert first is second


def test_an_upload_or_delete_replaces_the_cache(warehouse):
    first = warehouse.save_upload("cached", csv_files())
    assert warehouse.get("cached").sha256() == first.sha256  # now cached

    changed = replace_column(csv_files(), "refunds", "amount", "0.01")
    second = warehouse.save_upload("cached", changed)
    assert second.sha256 != first.sha256
    assert warehouse.get("cached").sha256() == second.sha256  # not the cached first

    assert warehouse.delete("cached") is True
    with pytest.raises(DatasetError):
        warehouse.get("cached")


def test_exists_never_reports_a_dataset_outside_the_runtime_directory(tmp_path):
    runtime = tmp_path / "datasets"
    runtime.mkdir()
    (tmp_path / "meta.json").write_text("{}")  # the parent looks like a dataset
    warehouse = Warehouse(Path("data/demo"), runtime)
    assert warehouse.exists("..") is False
    assert warehouse.exists("../..") is False
    assert warehouse.exists("demo") is True  # the seed still resolves


def test_declared_contract_upload_validates_join_numeric_and_date_fields(warehouse, tmp_path):
    import json

    from crosscheck.metric_contracts import load_contracts
    from crosscheck.metrics import unregister_metric

    join_contract = {
        "metrics": [
            {
                "name": "events_logged_checked",
                "requires": ["tickets", "ticket_events"],
                "filter_table": "tickets",
                "first_pass_sql": "SELECT COUNT(*) AS value FROM ticket_events",
                "verified_sql": (
                    "SELECT COUNT(*) AS value FROM ticket_events e "
                    "JOIN tickets ON tickets.ticket_id = e.ticket_id WHERE {filters}"
                ),
                "independent": {
                    "table": "ticket_events",
                    "join_key": "ticket_id",
                    "op": "count",
                },
                "keywords": ["events checked"],
            }
        ]
    }
    path = tmp_path / "events_checked.json"
    path.write_text(json.dumps(join_contract))
    load_contracts(path)
    try:
        broken = _custom_files()
        broken["tickets.csv"] = (
            b"segment,created_at\nenterprise,2026-07-05\nsmb,2026-08-05\n"
        )
        with pytest.raises(DatasetError, match="join column 'ticket_id'"):
            warehouse.save_upload("bad-join", broken)
    finally:
        unregister_metric("events_logged_checked")

    numeric_contract = {
        "metrics": [
            {
                "name": "ticket_hours_checked",
                "requires": ["tickets"],
                "filter_table": "tickets",
                "first_pass_sql": "SELECT SUM(hours) AS value FROM tickets WHERE {filters}",
                "independent": {"table": "tickets", "op": "sum", "field": "hours"},
                "keywords": ["ticket hours checked"],
            }
        ]
    }
    path.write_text(json.dumps(numeric_contract))
    load_contracts(path)
    try:
        missing = {"tickets.csv": b"ticket_id,segment,created_at\nT-1,enterprise,2026-07-05\n"}
        with pytest.raises(DatasetError, match="missing numeric column 'hours'"):
            warehouse.save_upload("missing-hours", missing)
        non_numeric = {
            "tickets.csv": (
                b"ticket_id,segment,created_at,hours\n"
                b"T-1,enterprise,2026-07-05,not-a-number\n"
            )
        }
        with pytest.raises(DatasetError, match="hours must be numeric"):
            warehouse.save_upload("bad-hours", non_numeric)
        bad_date = {
            "tickets.csv": (
                b"ticket_id,segment,created_at,hours\n"
                b"T-1,enterprise,July 5th,3.5\n"
            )
        }
        with pytest.raises(DatasetError, match="created_at must use ISO dates"):
            warehouse.save_upload("bad-date", bad_date)
        good = {
            "tickets.csv": (
                b"ticket_id,segment,created_at,hours\n"
                b"T-1,enterprise,2026-07-05,3.5\n"
            )
        }
        assert warehouse.save_upload("good-hours", good).tables == {"tickets": 1}
    finally:
        unregister_metric("ticket_hours_checked")
