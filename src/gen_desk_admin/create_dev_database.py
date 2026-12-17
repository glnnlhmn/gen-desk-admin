"""Path: src/gen_desk_admin/create_dev_database.py

Provision and initialize Gen-Desk SQLite environment databases (DEV, TEST, STAGING, PROD).

Operational Role:
    Resolves environment database configurations from gen-desk's pyproject.toml via
    gen_desk_admin.config.resolve_environment_config(), optionally resets existing
    database files and WAL/SHM sidecars when --reset is requested, ensures the
    target database parent directory exists prior to provisioning, enforces WAL
    concurrency PRAGMAs via DatabaseSessionManager, and executes modular analytical
    DDL migrations via SchemaManager.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gen_desk.db.schema.manager import SchemaManager
from gen_desk.db.session import DatabaseSessionManager
from gen_desk_admin.config import resolve_environment_config

__version__ = "1.0.0+build.3"

__all__ = [
    "build_parser",
    "create_environment_database",
    "main",
]


def _remove_existing_sqlite_files(db_path: Path) -> None:
    """Remove existing SQLite WAL/SHM sidecars and database file.

    Removes sidecars before the primary database file so a locked sidecar
    leaves the primary database intact. Raises a contextual PermissionError
    or OSError identifying the locked file path.
    """
    for candidate in (
        Path(f"{db_path}-wal"),
        Path(f"{db_path}-shm"),
        db_path,
    ):
        if not candidate.exists():
            continue
        try:
            candidate.unlink()
        except PermissionError as exc:
            raise PermissionError(
                f"Cannot remove locked SQLite file '{candidate}' during --reset. "
                "Close any open database connections or pause Google Drive sync and retry."
            ) from exc
        except OSError as exc:
            raise OSError(
                f"Failed to remove SQLite file '{candidate}' during --reset: {exc}"
            ) from exc


def create_environment_database(
    env_name: str = "DEV",
    root_dir: str | Path = ".",
    *,
    reset: bool = False,
) -> Path:
    """Create and initialize an environment database from gen-desk's pyproject.toml.

    Args:
        env_name: Target environment key ('DEV', 'TEST', 'STAGING', 'PROD').
        root_dir: Target gen-desk workspace directory containing pyproject.toml.
        reset: If True, removes any existing database file and WAL/SHM sidecars
            before provisioning the fresh schema.

    Returns:
        Path: Canonical resolved path to the initialized database file.

    Raises:
        FileNotFoundError: If pyproject.toml does not exist in root_dir.
        KeyError: If target environment is not configured under [tool.gen_desk.environments].
        PermissionError: If an existing SQLite, WAL, or SHM file is locked during reset.
    """
    resolved = resolve_environment_config(env_name=env_name, root_dir=root_dir)
    db_path = resolved.db_path

    if reset:
        _remove_existing_sqlite_files(db_path)

    # Create parent directory only at provisioning time, not during read-only config resolution.
    db_path.parent.mkdir(parents=True, exist_ok=True)

    session_mgr = DatabaseSessionManager(config=resolved.database_config)
    schema_mgr = SchemaManager(session_manager=session_mgr)
    applied_versions = schema_mgr.init_db()
    current_version = schema_mgr.get_current_version()

    print(
        f"[{resolved.env_name}] Successfully initialized {db_path} "
        f"(applied migrations: {applied_versions}, schema version: v{current_version})"
    )
    return db_path


def build_parser() -> argparse.ArgumentParser:
    """Construct command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="gd-init-db",
        description="Provision and initialize environment SQLite database from pyproject.toml.",
    )
    parser.add_argument(
        "--env",
        type=str,
        default="DEV",
        help="Target environment name to provision ('DEV', 'TEST', 'STAGING', 'PROD'; default: 'DEV').",
    )
    parser.add_argument(
        "--root",
        type=str,
        default=".",
        help="Target gen-desk workspace root directory (default: '.').",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate the target SQLite database file from scratch.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI execution entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        create_environment_database(
            env_name=args.env,
            root_dir=args.root,
            reset=bool(args.reset),
        )
        return 0
    except Exception as exc:
        print(
            f"Error provisioning {args.env.upper()} database: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
