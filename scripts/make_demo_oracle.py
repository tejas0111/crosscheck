#!/usr/bin/env python3
"""Create a reformatted second extract of the shipped demo for oracle plumbing tests.

This is NOT an external financial oracle or certified GL: it re-serialises the
shipped seed CSVs in a different row order and numeric formatting so the
independent-source oracle path can be exercised in CI. Real deployments should
point CROSSCHECK_ORACLE_DATASET at a separately produced ledger/warehouse extract.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: make_demo_oracle.py <output_dir>", file=sys.stderr)
        return 2
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    source = ROOT / "data" / "demo"
    for csv_path in sorted(source.glob("*.csv")):
        with csv_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fields = reader.fieldnames or []
            rows = list(reader)
        rows.reverse()  # independent row order, same canonical content
        with (target / csv_path.name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        key: (
                            f"{float(value):.2f}"
                            if key in {"unit_price", "amount"} and value
                            else value
                        )
                        for key, value in row.items()
                    }
                )
    (target / "ORACLE-NOTE.txt").write_text(
        "Demo oracle plumbing fixture: reformatted second extract of data/demo. "
        "Not an externally certified ledger total.\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
