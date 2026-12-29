"""Runtime operator oracle selection, persisted in ``<data_dir>/oracle.json``.

An operator can nominate one of their uploaded datasets (an extract produced outside
Crosscheck) as the independent oracle, and require accepted answers to bind it. The
orchestrator reloads this selection before each run, and verification resolves the
same dataset so ``oracle.present`` / ``oracle.source-agrees`` are checked in the API.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

FILENAME = "oracle.json"


def _path(data_dir: str | Path) -> Path:
    return Path(data_dir) / FILENAME


def load_oracle_config(data_dir: str | Path) -> dict[str, Any] | None:
    """Return ``{"dataset": name, "required": bool}`` or None when no oracle is set."""
    path = _path(data_dir)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("dataset"), str)
        or not data["dataset"]
    ):
        return None
    return {"dataset": data["dataset"], "required": bool(data.get("required", True))}


def save_oracle_config(
    data_dir: str | Path, dataset: str, required: bool = True
) -> dict[str, Any]:
    """Atomically persist the runtime oracle selection."""
    path = _path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    config = {"dataset": dataset, "required": bool(required)}
    temp = path.with_name(f".{FILENAME}.{os.getpid()}.tmp")
    try:
        temp.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return config


def clear_oracle_config(data_dir: str | Path) -> bool:
    """Remove the runtime oracle selection; True when a file was removed."""
    path = _path(data_dir)
    existed = path.exists()
    path.unlink(missing_ok=True)
    return existed
