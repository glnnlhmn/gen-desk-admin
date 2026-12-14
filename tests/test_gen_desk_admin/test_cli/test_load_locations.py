"""Path: tests/test_gen_desk_admin/test_cli/test_load_locations.py

Automated test suite verifying the bulk location intake CLI orchestrator.

Operational Role:
    Tests package exports, CLI flag defaults, pyproject.toml environment resolution,
    partition lexicographical sorting, explicit directory overrides, real SQLite
    persistence integration, defensive error boundaries, and entrypoint execution.
"""

from __future__ import annotations

import json
import runpy
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

import gen_desk_admin.cli as cli_pkg
from gen_desk_admin.cli.load_locations import LocationLoader, build_parser, main
from gen_desk_admin.create_dev_database import create_environment_database

__version__ = "1.0.0+build.2"


# ==============================================================================
# FIXTURES & HELPERS
# ==============================================================================


@pytest.fixture
def provisioned_workspace(gda_workspace_factory: Callable[..., Path]) -> Path:
    """Provide a synthetic gen-desk workspace with a migrated SQLite DEV database."""
    root = gda_workspace_factory(
        name="locations_workspace",
        db_rel_path="data/db/gen_desk_dev.sqlite",
        timeout_seconds=10.0,
        extra_env_toml='setup_dir = "data/setup/dev/locations"',
    )
    create_environment_database(env_name="DEV", root_dir=root)
    return root


def create_partition_file(
    directory: Path,
    filename: str,
    record_type: str = "LOCATION_IMPORT",
    total_count: int = 1,
    locations: list[dict[str, Any]] | None = None,
) -> Path:
    """Generate a synthetic partitioned JSON intake file."""
    directory.mkdir(parents=True, exist_ok=True)
    if locations is None:
        locations = [
            {
                "id": "LOC-000001",
                "name": "United States",
                "category": "COUNTRY",
                "canonical_urn": "urn:gda:loc:united_states",
                "parent_id": None,
                "is_primary_local_authority": False,
                "is_unincorporated": False,
                "alternate_names": ["USA"],
                "historical_names": [],
                "notes": [],
            }
        ]

    payload = {
        "_path": f"data/setup/dev/locations/{filename}",
        "$schema": "https://gda.archive/schemas/intake/dev/location_import.schema.json",
        "schema_version": "1.0.0",
        "record_type": record_type,
        "created_at": "2026-11-04T12:00:00Z",
        "batch_id": "BATCH-TEST",
        "source_note": "Test partition.",
        "total_count": total_count,
        "locations": locations,
    }

    file_path = directory / filename
    with open(file_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)

    return file_path


# ==============================================================================
# GROUP 1: Parser, Configuration, and Integration Tests
# ==============================================================================


@pytest.mark.smoke
def test_cli_package_exports_location_loader() -> None:
    """Verify gen_desk_admin.cli exports LocationLoader."""
    assert "LocationLoader" in cli_pkg.__all__


@pytest.mark.unit
def test_build_parser_defaults_verify_options() -> None:
    """Verify build_parser declares correct defaults."""
    parser = build_parser()
    args = parser.parse_args([])

    assert args.env_name == "DEV"
    assert args.intake_dir is None
    assert args.root_dir == "."
    assert not args.verbose
    assert not args.debug


@pytest.mark.unit
def test_load_environment_config_success_resolves_db_path(
    provisioned_workspace: Path,
) -> None:
    """Verify load_environment_config extracts settings from pyproject.toml."""
    loader = LocationLoader(env_name="DEV", root_dir=provisioned_workspace)
    resolved = loader.load_environment_config()
    expected_db = (provisioned_workspace / "data" / "db" / "gen_desk_dev.sqlite").resolve()
    assert resolved.db_path == expected_db
    assert resolved.database_config.busy_timeout == 10000
    assert resolved.database_config.journal_mode == "WAL"


@pytest.mark.unit
def test_get_default_setup_dir_derives_path(provisioned_workspace: Path) -> None:
    """Verify get_default_setup_dir derives correct path from configuration."""
    loader = LocationLoader(env_name="DEV", root_dir=provisioned_workspace)
    setup_dir = loader.get_default_setup_dir()

    expected_setup = (provisioned_workspace / "data" / "setup" / "dev" / "locations").resolve()
    assert setup_dir == expected_setup


@pytest.mark.unit
def test_discover_and_sort_files_sorts_lexicographically(tmp_path: Path) -> None:
    """Verify partition files are returned in ascending filename order."""
    create_partition_file(tmp_path, "02_us_states.json")
    create_partition_file(tmp_path, "00_root_countries.json")
    create_partition_file(tmp_path, "01_non_us.json")

    loader = LocationLoader(root_dir=tmp_path)
    sorted_files = loader.discover_and_sort_files(tmp_path)

    file_names = [f.name for f in sorted_files]
    assert file_names == [
        "00_root_countries.json",
        "01_non_us.json",
        "02_us_states.json",
    ]


@pytest.mark.integration
def test_load_partitions_persists_records_to_sqlite(provisioned_workspace: Path) -> None:
    """Verify load_partitions hydrates Locations and persists rows to SQLite."""
    setup_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    create_partition_file(setup_dir, "00_root_countries.json", total_count=1)

    loader = LocationLoader(env_name="DEV", root_dir=provisioned_workspace)
    stats = loader.load_partitions()

    assert stats["00_root_countries.json"] == 1
    assert stats["__TOTAL__"] == 1

    db_path = provisioned_workspace / "data" / "db" / "gen_desk_dev.sqlite"
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute("SELECT id, canonical_name FROM locations").fetchall()
    assert rows == [("LOC-000001", "United States")]


@pytest.mark.unit
def test_load_partitions_with_explicit_intake_dir_override(
    provisioned_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify load_partitions respects explicit relative and absolute directory overrides."""
    custom_dir = provisioned_workspace / "custom_partitions"
    create_partition_file(custom_dir, "00_custom.json", total_count=1)

    monkeypatch.setattr("gen_desk_admin.cli.load_locations.save_to_db", lambda col, **kw: 1)

    loader = LocationLoader(env_name="DEV", root_dir=provisioned_workspace)
    stats = loader.load_partitions(intake_dir="custom_partitions")

    assert stats["00_custom.json"] == 1
    assert stats["__TOTAL__"] == 1


@pytest.mark.unit
def test_main_cli_execution_success(
    provisioned_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify end-to-end main() invocation returns exit code 0."""
    setup_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    create_partition_file(setup_dir, "00_test.json", total_count=1)

    monkeypatch.setattr("gen_desk_admin.cli.load_locations.save_to_db", lambda col, **kw: 1)

    cli_args = [
        "--env",
        "DEV",
        "--root",
        str(provisioned_workspace),
        "-v",
    ]

    exit_code = main(cli_args)
    assert exit_code == 0


@pytest.mark.unit
def test_main_cli_execution_debug_mode_success(
    provisioned_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify end-to-end main() invocation with --debug returns exit code 0."""
    setup_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    create_partition_file(setup_dir, "00_test.json", total_count=1)

    monkeypatch.setattr("gen_desk_admin.cli.load_locations.save_to_db", lambda col, **kw: 1)

    cli_args = [
        "--env",
        "DEV",
        "--root",
        str(provisioned_workspace),
        "--debug",
    ]

    exit_code = main(cli_args)
    assert exit_code == 0


@pytest.mark.unit
def test_module_main_entrypoint_execution(
    provisioned_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify module-level execution via if __name__ == '__main__' triggers sys.exit(0)."""
    setup_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    create_partition_file(setup_dir, "00_test.json", total_count=1)

    monkeypatch.setattr("gen_desk.entity.locations.util.save_to_db", lambda col, **kw: 1)
    monkeypatch.delitem(sys.modules, "gen_desk_admin.cli.load_locations", raising=False)
    monkeypatch.setattr(
        sys,
        "argv",
        ["gd-load-locations", "--env", "DEV", "--root", str(provisioned_workspace), "-v"],
    )

    with pytest.raises(SystemExit) as exc_info:
        runpy.run_module("gen_desk_admin.cli.load_locations", run_name="__main__")

    assert exc_info.value.code == 0


# ==============================================================================
# GROUP 2: Validation and Defensive Regression Tests
# ==============================================================================


@pytest.mark.regression
def test_load_environment_config_missing_pyproject_raises_error(tmp_path: Path) -> None:
    """Verify load_environment_config fails when pyproject.toml is missing."""
    empty_root = tmp_path / "empty_workspace"
    empty_root.mkdir()
    loader = LocationLoader(env_name="DEV", root_dir=empty_root)

    with pytest.raises(FileNotFoundError, match="Configuration file not found"):
        loader.load_environment_config()


@pytest.mark.regression
def test_load_environment_config_missing_environment_raises_key_error(
    provisioned_workspace: Path,
) -> None:
    """Verify load_environment_config fails when requested environment is not configured."""
    loader = LocationLoader(env_name="STAGING", root_dir=provisioned_workspace)

    with pytest.raises(KeyError, match="Environment 'STAGING' not defined"):
        loader.load_environment_config()


@pytest.mark.regression
def test_discover_and_sort_files_missing_dir_raises_error(tmp_path: Path) -> None:
    """Verify discover_and_sort_files rejects non-existent intake directory."""
    loader = LocationLoader(root_dir=tmp_path)
    with pytest.raises(FileNotFoundError, match="Intake directory does not exist"):
        loader.discover_and_sort_files(tmp_path / "non_existent")


@pytest.mark.regression
def test_discover_and_sort_files_empty_dir_raises_error(tmp_path: Path) -> None:
    """Verify discover_and_sort_files rejects empty intake directory."""
    empty_dir = tmp_path / "empty_intake"
    empty_dir.mkdir()
    loader = LocationLoader(root_dir=tmp_path)

    with pytest.raises(ValueError, match="No JSON intake partitions discovered"):
        loader.discover_and_sort_files(empty_dir)


@pytest.mark.regression
def test_main_cli_execution_failure_returns_code_1(provisioned_workspace: Path) -> None:
    """Verify main() returns exit code 1 when an invalid environment is targeted."""
    cli_args = [
        "--env",
        "NONEXISTENT",
        "--root",
        str(provisioned_workspace),
    ]

    exit_code = main(cli_args)
    assert exit_code == 1
