"""Self-contained verification bundles: receipt + dataset CSVs + metric contract.

An auditor should not have to reconstruct which CSV snapshot or custom contract a
receipt was issued against. This module packages everything `crosscheck verify`
needs for one run into a single zip (plus a short README with the exact command).
"""

from __future__ import annotations

import io
import json
import tempfile
import zipfile
from pathlib import Path

from .dataset import Dataset
from .metric_contracts import raw_contract
from .models import Receipt


def verification_bundle(receipt: Receipt, dataset: Dataset) -> bytes:
    """Return zip bytes: receipt.json, data/*.csv, optional contract, README."""
    if dataset.sha256() != receipt.dataset_sha256:
        raise ValueError("dataset snapshot does not match the receipt's dataset hash")
    raw = raw_contract(receipt.metric)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "receipt.json",
            json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        )
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            dataset.write_csvs(data_dir)
            for path in sorted(data_dir.glob("*.csv")):
                archive.write(path, f"data/{path.name}")
        if raw is not None:
            archive.writestr(
                "metric_contracts.json",
                json.dumps({"metrics": [raw]}, indent=2, sort_keys=True) + "\n",
            )
        contract_env = (
            "CROSSCHECK_METRIC_CONTRACTS=metric_contracts.json " if raw is not None else ""
        )
        readme = (
            f"Crosscheck verification bundle - run {receipt.run_id}\n"
            f"metric: {receipt.metric or '(legacy receipt)'}\n"
            f"dataset sha256: {receipt.dataset_sha256}\n"
            f"receipt sha256: {receipt.receipt_hash}\n"
            "\n"
            "Unzip this archive, then from the extracted directory run:\n"
            "\n"
            f"  {contract_env}crosscheck verify receipt.json --dataset data\n"
            "\n"
            "Expected result: RECEIPT VERIFIED. The data/ folder is the immutable dataset\n"
            "snapshot sealed by the receipt; verification re-executes both the accepted and\n"
            "rejected derivations. No network, model key or run database is required.\n"
            "For a hosted receipt signed with the service key, the bundled public key is\n"
            "used automatically; for a custom signing key set CROSSCHECK_RECEIPT_KEY.\n"
        )
        archive.writestr("README.txt", readme)
    return buffer.getvalue()
