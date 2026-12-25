"""The development scripts have to be as recoverable as the product."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def _mutate_module():
    spec = importlib.util.spec_from_file_location("mutate", Path("scripts/mutate.py"))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_execution_uses_the_exact_validated_statement():
    """Only comment-stripped validated SQL is executed; artifacts keep original text."""
    import pytest

    from crosscheck.dataset import demo_dataset
    from crosscheck.tools.sql import SQLError, SQLSandbox

    with SQLSandbox(demo_dataset()) as sandbox:
        result = sandbox.execute("SELECT COUNT(*) FROM orders /* hidden */")
        assert result.sql == "SELECT COUNT(*) FROM orders /* hidden */"
        assert result.scalar() == 620.0
        with pytest.raises(SQLError):
            sandbox.execute("SELECT 1; -- hidden\nSELECT 2")


def test_an_interrupted_mutation_run_is_recovered(tmp_path):
    """SIGKILL skips `finally`: the next run must restore the saved originals."""
    mutate = _mutate_module()
    root = tmp_path / "repo"
    target = root / "src" / "file.py"
    target.parent.mkdir(parents=True)
    target.write_text("mutated")
    backup = tmp_path / "backup" / "src" / "file.py"
    backup.parent.mkdir(parents=True)
    backup.write_text("original")

    restored = mutate.restore_leftovers(backup_dir=tmp_path / "backup", root=root)

    assert target.read_text() == "original"
    assert restored == [target]
    assert not (tmp_path / "backup").exists()


def test_only_one_mutation_run_at_a_time(tmp_path):
    mutate = _mutate_module()
    lock_path = tmp_path / "lock"
    first = mutate.hold_lock(lock_path)
    assert first is not None
    assert mutate.hold_lock(lock_path) is None
    first.close()
    third = mutate.hold_lock(lock_path)
    assert third is not None
    third.close()


def test_the_mutation_catalogue_applies_and_compiles():
    """A rotted entry is a lie in the README's count - catch it without running."""
    mutate = _mutate_module()
    assert mutate.check_catalogue() == []
