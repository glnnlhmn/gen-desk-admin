"""Path: tests/test_gen_desk_admin/test_cli/test_load_setup.py

Automated test suite verifying the baseline setup loader CLI orchestrator.

Operational Role:
    Tests package exports, CLI flag defaults, pyproject.toml environment resolution,
    partition ordering, multi-entity dispatch, real SQLite persistence integration,
    debug logging paths, and entrypoint execution.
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
from gen_desk_admin.cli.load_setup import SetupLoader, build_parser, main
from gen_desk_admin.create_dev_database import create_environment_database

__version__ = "1.0.0+build.2"


# ==============================================================================
# FIXTURES & HELPERS
# ==============================================================================


@pytest.fixture
def provisioned_workspace(gda_workspace_factory: Callable[..., Path]) -> Path:
    """Provide a synthetic gen-desk workspace with a migrated SQLite DEV database."""
    root = gda_workspace_factory(
        name="setup_workspace",
        db_rel_path="data/db/gen_desk_dev.sqlite",
        timeout_seconds=10.0,
        extra_env_toml='intake_dir = "data/intake/dev"',
    )
    create_environment_database(env_name="DEV", root_dir=root)
    return root


def create_partition(
    directory: Path,
    filename: str,
    entity_type: str = "locations",
    record_type: str | None = None,
    total_count: int = 1,
    items: list[dict[str, Any]] | None = None,
) -> Path:
    """Generate a synthetic partitioned JSON setup file."""
    directory.mkdir(parents=True, exist_ok=True)
    if record_type is None:
        record_type = "LOCATION_IMPORT" if entity_type == "locations" else "SITE_IMPORT"

    if items is None:
        if entity_type == "locations":
            items = [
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
        else:
            items = [
                {
                    "id": "SID-000001",
                    "name": "Carlisle Hospital",
                    "category": "HOSPITAL",
                    "canonical_urn": "urn:gda:site:us:pa:cumberland:carlisle_hospital",
                    "location_id": "LOC-000001",
                    "is_active": False,
                }
            ]

    payload = {
        "_path": f"{directory.name}/{filename}",
        "$schema": f"https://gda.archive/schemas/intake/dev/{entity_type}_import.schema.json",
        "schema_version": "1.0.0",
        "record_type": record_type,
        "created_at": "2026-11-04T12:00:00Z",
        "batch_id": f"BATCH-{entity_type.upper()}-TEST",
        "source_note": "Test partition.",
        "total_count": total_count,
        entity_type: items,
    }

    file_path = directory / filename
    with open(file_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)

    return file_path


# ==============================================================================
# GROUP 1: Parser, Configuration, and Integration Tests
# ==============================================================================


@pytest.mark.smoke
def test_cli_package_exports_setup_loader() -> None:
    """Verify gen_desk_admin.cli exports SetupLoader."""
    assert "SetupLoader" in cli_pkg.__all__


@pytest.mark.unit
def test_build_parser_defaults_verify_options() -> None:
    """Verify build_parser declares correct defaults."""
    parser = build_parser()
    args = parser.parse_args([])

    assert args.env_name == "DEV"
    assert args.entity == "both"
    assert args.source_dir is None
    assert args.root_dir == "."
    assert not args.verbose
    assert not args.debug


@pytest.mark.unit
def test_load_environment_config_success_resolves_db_path(
    provisioned_workspace: Path,
) -> None:
    """Verify load_environment_config extracts settings from pyproject.toml."""
    loader = SetupLoader(env_name="DEV", root_dir=provisioned_workspace)
    resolved = loader.load_environment_config()

    expected_db = (provisioned_workspace / "data" / "db" / "gen_desk_dev.sqlite").resolve()
    assert resolved.db_path == expected_db
    assert resolved.database_config.busy_timeout == 10000
    assert resolved.database_config.journal_mode == "WAL"


@pytest.mark.unit
def test_get_default_setup_dir_resolves_locations_and_sites(
    provisioned_workspace: Path,
) -> None:
    """Verify get_default_setup_dir derives data/setup/dev/locations and sites."""
    loader = SetupLoader(env_name="DEV", root_dir=provisioned_workspace)
    assert (
        loader.get_default_setup_dir("locations")
        == (provisioned_workspace / "data" / "setup" / "dev" / "locations").resolve()
    )
    assert (
        loader.get_default_setup_dir("sites")
        == (provisioned_workspace / "data" / "setup" / "dev" / "sites").resolve()
    )


@pytest.mark.integration
def test_run_setup_both_entities_persists_to_sqlite(provisioned_workspace: Path) -> None:
    """Verify run_setup loads both locations and sites into SQLite end-to-end."""
    loc_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    site_dir = provisioned_workspace / "data" / "setup" / "dev" / "sites"

    create_partition(loc_dir, "00_loc.json", entity_type="locations")
    create_partition(site_dir, "00_site.json", entity_type="sites")

    loader = SetupLoader(env_name="DEV", root_dir=provisioned_workspace)
    stats = loader.run_setup(entity="both")

    assert stats["locations"] == 1
    assert stats["sites"] == 1

    db_path = provisioned_workspace / "data" / "db" / "gen_desk_dev.sqlite"
    with closing(sqlite3.connect(db_path)) as conn:
        loc_rows = conn.execute("SELECT id, canonical_name FROM locations").fetchall()
        site_rows = conn.execute("SELECT id, canonical_name FROM sites").fetchall()
    assert loc_rows == [("LOC-000001", "United States")]
    assert site_rows == [("SID-000001", "Carlisle Hospital")]


@pytest.mark.unit
def test_run_setup_locations_only(
    provisioned_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify run_setup loads only locations when entity='locations'."""
    loc_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    create_partition(loc_dir, "00_loc.json", entity_type="locations")

    monkeypatch.setattr("gen_desk_admin.cli.load_setup.save_locations_to_db", lambda col, **kw: 1)

    loader = SetupLoader(env_name="DEV", root_dir=provisioned_workspace)
    stats = loader.run_setup(entity="locations")

    assert "locations" in stats
    assert "sites" not in stats


@pytest.mark.unit
def test_run_setup_sites_only_with_directory_override(
    provisioned_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify run_setup respects explicit directory override for sites."""
    custom_dir = provisioned_workspace / "custom_sites"
    create_partition(custom_dir, "custom_site.json", entity_type="sites")

    monkeypatch.setattr("gen_desk_admin.cli.load_setup.save_sites_to_db", lambda col, **kw: 1)

    loader = SetupLoader(env_name="DEV", root_dir=provisioned_workspace)
    stats = loader.run_setup(entity="sites", source_dir=custom_dir)

    assert stats["sites"] == 1


@pytest.mark.unit
def test_main_cli_execution_success(
    provisioned_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify end-to-end main() invocation returns exit code 0."""
    loc_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    site_dir = provisioned_workspace / "data" / "setup" / "dev" / "sites"
    create_partition(loc_dir, "00_loc.json", entity_type="locations")
    create_partition(site_dir, "00_site.json", entity_type="sites")

    monkeypatch.setattr("gen_desk_admin.cli.load_setup.save_locations_to_db", lambda col, **kw: 1)
    monkeypatch.setattr("gen_desk_admin.cli.load_setup.save_sites_to_db", lambda col, **kw: 1)

    cli_args = [
        "--env",
        "DEV",
        "--entity",
        "both",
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
    loc_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    site_dir = provisioned_workspace / "data" / "setup" / "dev" / "sites"
    create_partition(loc_dir, "00_loc.json", entity_type="locations")
    create_partition(site_dir, "00_site.json", entity_type="sites")

    monkeypatch.setattr("gen_desk_admin.cli.load_setup.save_locations_to_db", lambda col, **kw: 1)
    monkeypatch.setattr("gen_desk_admin.cli.load_setup.save_sites_to_db", lambda col, **kw: 1)

    cli_args = [
        "--env",
        "DEV",
        "--entity",
        "both",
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
    loc_dir = provisioned_workspace / "data" / "setup" / "dev" / "locations"
    site_dir = provisioned_workspace / "data" / "setup" / "dev" / "sites"
    create_partition(loc_dir, "00_loc.json", entity_type="locations")
    create_partition(site_dir, "00_site.json", entity_type="sites")

    monkeypatch.setattr("gen_desk.entity.locations.util.save_to_db", lambda col, **kw: 1)
    monkeypatch.setattr("gen_desk.entity.sites.util.save_to_db", lambda col, **kw: 1)
    monkeypatch.delitem(sys.modules, "gen_desk_admin.cli.load_setup", raising=False)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "gd-load-setup",
            "--env",
            "DEV",
            "--entity",
            "both",
            "--root",
            str(provisioned_workspace),
            "-v",
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        runpy.run_module("gen_desk_admin.cli.load_setup", run_name="__main__")

    assert exc_info.value.code == 0


# ==============================================================================
# GROUP 2: Validation and Defensive Regression Tests
# ==============================================================================


@pytest.mark.regression
def test_load_environment_config_missing_pyproject_raises_error(tmp_path: Path) -> None:
    """Verify load_environment_config fails when pyproject.toml is missing."""
    empty_root = tmp_path / "empty_workspace"
    empty_root.mkdir()
    loader = SetupLoader(env_name="DEV", root_dir=empty_root)

    with pytest.raises(FileNotFoundError, match="Configuration file not found"):
        loader.load_environment_config()


@pytest.mark.regression
def test_load_environment_config_missing_environment_raises_key_error(
    provisioned_workspace: Path,
) -> None:
    """Verify load_environment_config fails when requested environment is not configured."""
    loader = SetupLoader(env_name="STAGING", root_dir=provisioned_workspace)

    with pytest.raises(KeyError, match="Environment 'STAGING' not defined"):
        loader.load_environment_config()


@pytest.mark.regression
def test_get_default_setup_dir_invalid_type_raises_error(provisioned_workspace: Path) -> None:
    """Verify get_default_setup_dir rejects unsupported entity keys."""
    loader = SetupLoader(env_name="DEV", root_dir=provisioned_workspace)
    with pytest.raises(ValueError, match="Unsupported entity type"):
        loader.get_default_setup_dir("unsupported")


@pytest.mark.regression
def test_discover_and_sort_files_missing_dir_raises_error(tmp_path: Path) -> None:
    """Verify discover_and_sort_files rejects non-existent intake directory."""
    loader = SetupLoader(root_dir=tmp_path)
    with pytest.raises(FileNotFoundError, match="Setup directory does not exist"):
        loader.discover_and_sort_files(tmp_path / "non_existent")


@pytest.mark.regression
def test_discover_and_sort_files_empty_dir_raises_error(tmp_path: Path) -> None:
    """Verify discover_and_sort_files rejects empty intake directory."""
    empty_dir = tmp_path / "empty_dir"
    empty_dir.mkdir()
    loader = SetupLoader(root_dir=tmp_path)

    with pytest.raises(ValueError, match="No JSON setup partitions discovered"):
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
