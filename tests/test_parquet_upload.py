"""Parquet and mixed multipart uploads use the same warehouse as CSV."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crosscheck.api import create_app
from crosscheck.config import Settings
from crosscheck.dataset import demo_dataset
from crosscheck.events import EventStore
from crosscheck.store import RunStore
from crosscheck.warehouse import DatasetError, Warehouse

duckdb = pytest.importorskip("duckdb")


@pytest.fixture
def warehouse(tmp_path):
    return Warehouse(Path("data/demo"), tmp_path / "datasets")


@pytest.fixture
def files(tmp_path):
    demo = demo_dataset()
    demo.write_csvs(tmp_path)
    result = {}
    with duckdb.connect() as conn:
        for table in demo.table_names:
            target = tmp_path / f"{table}.parquet"
            conn.execute(
                "COPY (SELECT * FROM read_csv_auto($source)) TO $target (FORMAT PARQUET)",
                {"source": str(tmp_path / f"{table}.csv"), "target": str(target)},
            )
            result[target.name] = target.read_bytes()
    return result


@pytest.mark.parametrize("mixed", [False, True])
def test_roundtrip(warehouse, files, tmp_path, mixed):
    if mixed:
        del files["orders.parquet"]
        files["orders.csv"] = (tmp_path / "orders.csv").read_bytes()
        files["refunds.PQ"] = files.pop("refunds.parquet")
    info = warehouse.save_upload("pq-demo", files)
    assert info.sha256 == warehouse.get(info.name).sha256() == demo_dataset().sha256()


def test_duplicate_stem(warehouse, files, tmp_path):
    files["orders.csv"] = (tmp_path / "orders.csv").read_bytes()
    with pytest.raises(DatasetError, match="duplicate table.*orders"):
        warehouse.save_upload("duplicate", files)


def test_invalid_parquet(warehouse):
    with pytest.raises(DatasetError, match="cannot read Parquet.*orders.pq"):
        warehouse.save_upload("broken", {"orders.pq": b"not parquet"})


def test_parquet_row_limit(warehouse, files, monkeypatch):
    monkeypatch.setattr("crosscheck.warehouse.MAX_ROWS_PER_TABLE", 10)
    with pytest.raises(DatasetError, match="more than 10 rows"):
        warehouse.save_upload("large", files)


@pytest.fixture
def client(warehouse):
    app = create_app(Settings(allow_local_datasets=True), EventStore(), RunStore(), warehouse)
    with TestClient(app) as client:
        yield client
    app.state.manager.shutdown()


def test_api_upload(client, warehouse, files):
    files["orders.PARQUET"] = files.pop("orders.parquet")
    files["refunds.pq"] = files.pop("refunds.parquet")
    response = client.post(
        "/api/datasets", data={"name": "pq-demo"}, files=[("files", item) for item in files.items()]
    )
    assert response.status_code == 201, response.text
    expected = demo_dataset().sha256()
    assert response.json()["sha256"] == warehouse.get("pq-demo").sha256() == expected
    assert set(response.json()["metrics"]) == {
        "revenue", "order_count", "aov", "refund_rate",
    }
    listing = client.get("/api/datasets")
    assert listing.status_code == 200
    assert next(d for d in listing.json() if d["name"] == "pq-demo")["sha256"] == expected


@pytest.mark.parametrize(
    "filename, detail", [("orders.xlsx", ".parquet"), ("orders.csv", "duplicate")]
)
def test_api_rejects_invalid_files(client, filename, detail):
    response = client.post(
        "/api/datasets",
        data={"name": "invalid"},
        files=[("files", ("orders.csv", b"id\n1")), ("files", (filename, b"id\n2"))],
    )
    assert response.status_code == 422
    assert detail in response.json()["detail"]
