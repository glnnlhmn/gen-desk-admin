"""Path: tests/test_gen_desk_admin/test_config.py

Unit and regression tests for gen_desk_admin.config.resolve_environment_config().
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gen_desk_admin.config import ResolvedEnvironmentConfig, resolve_environment_config

__version__ = "1.0.0+build.1"


def _write_pyproject(root: Path, db_rel_path: str = "data/db/gen_desk_dev.sqlite") -> Path:
    """Write a minimal gen-desk pyproject.toml with a DEV environment section."""
    pyproject = root / "pyproject.toml"
    pyproject.write_text(
        f"""
[project]
name = "gen-desk-test"
version = "0.0.0"

[tool.gen_desk.environments.DEV]
db_path = "{db_rel_path}"
""".strip()
        + "\n",
        encoding="utf-8",
    )
    return pyproject


# ==========================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Read-only config resolution returns normalized paths and metadata.
# ==========================================================================


@pytest.mark.smoke
@pytest.mark.unit
def test_resolve_environment_config_returns_bundle_without_creating_directories(
    tmp_path: Path,
) -> None:
    """Verify resolve_environment_config() is read-only and does not create db_path.parent."""
    _write_pyproject(tmp_path, db_rel_path="data/db/gen_desk_dev.sqlite")
    expected_db = (tmp_path / "data" / "db" / "gen_desk_dev.sqlite").resolve()
    assert not expected_db.parent.exists()

    resolved = resolve_environment_config(env_name="dev", root_dir=tmp_path)

    assert isinstance(resolved, ResolvedEnvironmentConfig)
    assert resolved.env_name == "DEV"
    assert resolved.root_dir == tmp_path.resolve()
    assert resolved.db_path == expected_db
    assert resolved.database_config.db_path == expected_db
    assert not (tmp_path / "data").exists()
    assert not expected_db.parent.exists()


# ==========================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing pyproject.toml and undefined environment key errors.
# ==========================================================================


@pytest.mark.regression
@pytest.mark.unit
def test_resolve_environment_config_missing_pyproject_raises_file_not_found(
    tmp_path: Path,
) -> None:
    """Verify resolve_environment_config() raises FileNotFoundError when pyproject.toml is absent."""
    with pytest.raises(FileNotFoundError, match="Configuration file not found"):
        resolve_environment_config(env_name="DEV", root_dir=tmp_path)


@pytest.mark.regression
@pytest.mark.unit
def test_resolve_environment_config_unknown_env_raises_key_error(
    tmp_path: Path,
) -> None:
    """Verify resolve_environment_config() raises KeyError for an unconfigured environment."""
    _write_pyproject(tmp_path)
    with pytest.raises(KeyError, match="PROD"):
        resolve_environment_config(env_name="PROD", root_dir=tmp_path)
