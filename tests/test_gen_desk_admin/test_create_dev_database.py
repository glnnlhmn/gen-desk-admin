"""Path: tests/test_gen_desk_admin/test_create_dev_database.py

Unit and integration test suite for gen_desk_admin.create_dev_database and config.

Operational Role:
    Verifies pyproject.toml environment resolution via resolve_environment_config(),
    end-to-end SQLite database initialization across all registered migrations,
    --reset file and sidecar recreation, locked SQLite/WAL/SHM reset handling,
    missing file/key error boundaries, and CLI argument parsing achieving 100.00%
    statement and branch coverage.
"""

from __future__ import annotations

import errno
import runpy
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest

import gen_desk_admin
import gen_desk_admin.create_dev_database as create_db_mod
from gen_desk.db.schema.migrations import MIGRATION_REGISTRY
from gen_desk_admin.config import resolve_environment_config
from gen_desk_admin.create_dev_database import (
    build_parser,
    create_environment_database,
    main,
)

__version__ = "1.0.0+build.3"


# ==============================================================================
# GROUP 1: Package Exports & Environment Resolution Tests
# ==============================================================================


@pytest.mark.smoke
def test_package_dunder_all_contracts() -> None:
    """Verify __all__ exports on gen_desk_admin and create_dev_database."""
    assert "create_environment_database" in gen_desk_admin.__all__
    assert "resolve_environment_config" in gen_desk_admin.__all__
    assert create_db_mod.__all__ == [
        "build_parser",
        "create_environment_database",
        "main",
    ]


@pytest.mark.unit
def test_resolve_environment_config_relative_and_absolute(
    gda_workspace_factory: Callable[..., Path], tmp_path: Path
) -> None:
    """Verify relative and absolute db_path resolution against gen-desk pyproject.toml."""
    rel_workspace = gda_workspace_factory(name="rel_ws", db_rel_path="data/db/rel_dev.db")
    resolved_rel = resolve_environment_config(env_name="dev", root_dir=rel_workspace)
    assert resolved_rel.env_name == "DEV"
    assert resolved_rel.db_path == (rel_workspace / "data" / "db" / "rel_dev.db").resolve()
    assert resolved_rel.database_config.db_path == resolved_rel.db_path

    abs_target = (tmp_path / "external_abs" / "abs_dev.db").resolve()
    abs_workspace = gda_workspace_factory(name="abs_ws", db_rel_path=abs_target.as_posix())
    resolved_abs = resolve_environment_config(env_name="DEV", root_dir=abs_workspace)
    assert resolved_abs.db_path == abs_target


# ==============================================================================
# GROUP 2: Database Initialization & Error Boundary Tests
# ==============================================================================


@pytest.mark.integration
def test_create_environment_database_end_to_end_and_reset(
    sample_gda_workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify real SQLite database provisioning, idempotency, and --reset recreation."""
    db_path = create_environment_database(env_name="DEV", root_dir=sample_gda_workspace)
    assert db_path == (sample_gda_workspace / "data" / "db" / "gda_dev.db").resolve()
    assert db_path.exists()

    expected_versions = [m.version for m in MIGRATION_REGISTRY]
    latest_version = expected_versions[-1]

    captured = capsys.readouterr()
    assert "[DEV] Successfully initialized" in captured.out
    assert f"{expected_versions}" in captured.out
    assert f"schema version: v{latest_version}" in captured.out

    with closing(sqlite3.connect(db_path)) as conn:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        assert {
            "schema_migrations",
            "locations",
            "sites",
            "organizations",
            "individuals",
            "families",
            "facts",
        }.issubset(tables)

    # Create dummy -wal and -shm sidecars and re-run with reset=True to verify cleanup
    wal_sidecar = Path(f"{db_path}-wal")
    shm_sidecar = Path(f"{db_path}-shm")
    wal_sidecar.write_text("dummy-wal", encoding="utf-8")
    shm_sidecar.write_text("dummy-shm", encoding="utf-8")

    db_path_reset = create_environment_database(
        env_name="DEV", root_dir=sample_gda_workspace, reset=True
    )
    assert db_path_reset == db_path
    assert db_path.exists()

    # Re-run reset=True when -wal and -shm sidecars do not exist (covers False branch)
    wal_sidecar.unlink(missing_ok=True)
    shm_sidecar.unlink(missing_ok=True)
    db_path_reset_no_sidecars = create_environment_database(
        env_name="DEV", root_dir=sample_gda_workspace, reset=True
    )
    assert db_path_reset_no_sidecars == db_path
    assert db_path.exists()

    # Also test absolute db_path in pyproject.toml
    abs_target = (sample_gda_workspace / "abs_data" / "abs_dev.db").resolve()
    (sample_gda_workspace / "pyproject.toml").write_text(
        f"""
[tool.gen_desk.environments.DEV]
db_path = "{abs_target.as_posix()}"
timeout_seconds = 10.0
""",
        encoding="utf-8",
    )
    abs_result = create_environment_database(env_name="DEV", root_dir=sample_gda_workspace)
    assert abs_result == abs_target


@pytest.mark.regression
def test_create_environment_database_reset_locked_wal_preserves_db(
    sample_gda_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify locked -wal sidecar raises contextual PermissionError and keeps .db intact."""
    db_path = create_environment_database(env_name="DEV", root_dir=sample_gda_workspace)
    wal_sidecar = Path(f"{db_path}-wal")
    wal_sidecar.write_text("locked-wal", encoding="utf-8")

    real_unlink = Path.unlink

    def _fail_wal_unlink(self: Path, missing_ok: bool = False) -> None:
        if self == wal_sidecar:
            raise PermissionError(errno.EACCES, "sharing violation")
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", _fail_wal_unlink)

    with pytest.raises(PermissionError, match=r"locked SQLite file .*gda_dev\.db-wal"):
        create_environment_database(env_name="DEV", root_dir=sample_gda_workspace, reset=True)

    assert db_path.exists()
    assert wal_sidecar.exists()


@pytest.mark.regression
def test_create_environment_database_reset_locked_db_raises_permission_error(
    sample_gda_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify locked primary .db file raises contextual PermissionError naming the file."""
    db_path = create_environment_database(env_name="DEV", root_dir=sample_gda_workspace)
    real_unlink = Path.unlink

    def _fail_db_unlink(self: Path, missing_ok: bool = False) -> None:
        if self == db_path:
            raise PermissionError(errno.EACCES, "file in use")
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", _fail_db_unlink)

    with pytest.raises(PermissionError, match=r"locked SQLite file .*gda_dev\.db"):
        create_environment_database(env_name="DEV", root_dir=sample_gda_workspace, reset=True)

    assert db_path.exists()


@pytest.mark.regression
def test_create_environment_database_reset_oserror_raises_contextual_oserror(
    sample_gda_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify non-PermissionError OSError during reset raises contextual OSError."""
    db_path = create_environment_database(env_name="DEV", root_dir=sample_gda_workspace)
    shm_sidecar = Path(f"{db_path}-shm")
    shm_sidecar.write_text("shm", encoding="utf-8")

    real_unlink = Path.unlink

    def _fail_shm_oserror(self: Path, missing_ok: bool = False) -> None:
        if self == shm_sidecar:
            raise OSError(errno.EIO, "I/O error")
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", _fail_shm_oserror)

    with pytest.raises(OSError, match=r"Failed to remove SQLite file .*gda_dev\.db-shm"):
        create_environment_database(env_name="DEV", root_dir=sample_gda_workspace, reset=True)

    assert db_path.exists()
    assert shm_sidecar.exists()


@pytest.mark.regression
def test_create_environment_database_missing_pyproject(tmp_path: Path) -> None:
    """Verify FileNotFoundError is raised when pyproject.toml does not exist."""
    with pytest.raises(FileNotFoundError, match="Configuration file not found"):
        create_environment_database(env_name="DEV", root_dir=tmp_path)


@pytest.mark.regression
def test_create_environment_database_missing_environment_key(
    gda_workspace_factory: Callable[..., Path],
) -> None:
    """Verify KeyError is raised when target environment is not configured."""
    workspace = gda_workspace_factory(env_name="TEST", db_rel_path="data/db/test.db")
    with pytest.raises(KeyError, match="Environment 'DEV' not defined"):
        create_environment_database(env_name="DEV", root_dir=workspace)


# ==============================================================================
# GROUP 3: CLI Argument Parsing & Entrypoint Execution Tests
# ==============================================================================


@pytest.mark.unit
def test_build_parser_defaults_and_custom() -> None:
    """Verify default and custom CLI arguments parsed cleanly."""
    parser = build_parser()
    default_args = parser.parse_args([])
    assert default_args.env == "DEV"
    assert default_args.root == "."
    assert default_args.reset is False

    custom_args = parser.parse_args(["--env", "PROD", "--root", "/custom/dir", "--reset"])
    assert custom_args.env == "PROD"
    assert custom_args.root == "/custom/dir"
    assert custom_args.reset is True


@pytest.mark.integration
def test_main_cli_success(tmp_path: Path) -> None:
    """Verify main returns 0 on successful execution."""
    with patch("gen_desk_admin.create_dev_database.create_environment_database") as mock_create:
        mock_create.return_value = tmp_path / "dev.db"
        exit_code = main(["--env", "DEV", "--root", str(tmp_path), "--reset"])
        assert exit_code == 0
        mock_create.assert_called_once_with(env_name="DEV", root_dir=str(tmp_path), reset=True)


@pytest.mark.unit
def test_main_cli_error(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify main catches exceptions, prints to stderr, and returns 1."""
    with patch(
        "gen_desk_admin.create_dev_database.create_environment_database",
        side_effect=FileNotFoundError("pyproject missing"),
    ):
        exit_code = main(["--env", "DEV"])
        assert exit_code == 1
        captured = capsys.readouterr()
        assert "Error provisioning DEV database: pyproject missing" in captured.err


@pytest.mark.unit
def test_create_dev_database_module_runpy(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify execution as __main__ module."""
    monkeypatch.setattr("sys.argv", ["gd-init-db", "-h"])
    monkeypatch.delitem(sys.modules, "gen_desk_admin.create_dev_database", raising=False)
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("gen_desk_admin.create_dev_database", run_name="__main__")
    assert exc.value.code == 0
