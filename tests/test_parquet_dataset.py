from pathlib import Path

import pytest

from crosscheck import cli
from crosscheck.config import Settings
from crosscheck.dataset import Dataset, demo_dataset, load_dataset
from crosscheck.events import EventStore
from crosscheck.models import Receipt
from crosscheck.orchestrator import Orchestrator
from crosscheck.receipts import verify_receipt
from crosscheck.store import RunStore

duckdb = pytest.importorskip("duckdb")
QUESTION = "What was net revenue in Q3 for enterprise customers?"


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    demo = demo_dataset()
    demo.write_csvs(tmp_path / "csv")
    with duckdb.connect() as conn:
        for table in demo.table_names:
            source = tmp_path / "csv" / f"{table}.csv"
            target = tmp_path / f"{table}.parquet"
            conn.execute(
                "COPY (SELECT * FROM read_csv_auto($source)) TO $target (FORMAT PARQUET)",
                {"source": str(source), "target": str(target)},
            )
    return tmp_path


def test_pack_matches_demo(pack):
    demo = demo_dataset()
    loaded = Dataset.load_parquet_dir(pack)
    assert loaded.table_names == demo.table_names
    assert loaded.tables == demo.tables
    assert loaded.sha256() == demo.sha256() == load_dataset(pack).sha256()
    (pack / "priority.csv").write_text("id\n1\n")
    assert load_dataset(pack).table_names == ["priority"]


def test_cli_receipt(pack, capsys):
    args = ["--dataset", str(pack), "--db", str(pack / "runs.db")]
    assert cli.main(["run", QUESTION, "--json", *args]) == 0
    receipt = Receipt.model_validate_json(capsys.readouterr().out)
    assert receipt.dataset == pack.name
    assert receipt.answer.value == pytest.approx(97653.58, abs=0.001)
    assert all(check.ok for check in verify_receipt(receipt, Dataset.load_parquet_dir(pack)))


@pytest.mark.parametrize("suffix", [".pq", ".parquet"])
def test_single_file_and_orchestrator(tmp_path, suffix):
    path = tmp_path / f"sales{suffix}"
    with duckdb.connect() as conn:
        conn.execute(
            "COPY (SELECT DATE '2026-07-01' AS day_of_sale, "
            "TIMESTAMP '2026-07-01 12:34:56' AS ts, 1.25::DECIMAL(5,2) AS price, "
            "'abc'::BLOB AS payload) TO ? (FORMAT PARQUET)", [str(path)]
        )
    loaded = load_dataset(path)
    assert loaded.table_names == ["sales"]
    row = loaded.table("sales")[0]
    assert row["day_of_sale"] == "2026-07-01"
    assert row["ts"] == "2026-07-01T12:34:56"
    assert isinstance(row["price"], float) and row["price"] == 1.25
    assert isinstance(row["payload"], str)
    assert Dataset.load_parquet(path, name="custom").table_names == ["custom"]
    runner = Orchestrator(Settings(dataset_path=str(tmp_path)), EventStore(), RunStore())
    assert runner._dataset_for_run({}).tables == loaded.tables


def test_invalid_and_empty_parquet(tmp_path):
    path = tmp_path / "bad.parquet"
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="bad.parquet"):
        load_dataset(tmp_path)
    with duckdb.connect() as conn:
        conn.execute("COPY (SELECT 1 AS id LIMIT 0) TO ? (FORMAT PARQUET)", [str(path)])
    with pytest.raises(ValueError, match="bad.parquet"):
        Dataset.load_parquet(path)
