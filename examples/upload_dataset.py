#!/usr/bin/env python3
"""Upload a dataset through the SDK, run against it, then remove it.

    crosscheck serve --port 8000        # in another terminal
    python examples/upload_dataset.py

The CSVs are generated in memory from the shipped demo warehouse, so this needs
no input files.
"""

from __future__ import annotations

import csv
import io

from crosscheck.client import Client
from crosscheck.dataset import demo_dataset

NAME = "sdk-example"


def csv_files() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for table, rows in demo_dataset().tables.items():
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        files[f"{table}.csv"] = buffer.getvalue().encode()
    return files


def main() -> int:
    with Client("http://localhost:8000") as cc:
        info = cc.upload_dataset(NAME, csv_files())
        print(f"uploaded {info['name']}: {info['tables']} sha {info['sha256'][:12]}")
        try:
            result = cc.ask("How many orders were there in Q3 for enterprise customers?", NAME)
            print("answer:", result.answer["display"] if result.answer else "escalated")
        finally:
            cc.delete_dataset(NAME)
            print(f"deleted {NAME}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
