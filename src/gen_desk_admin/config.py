"""Path: src/gen_desk_admin/config.py

Shared environment configuration resolution against gen-desk pyproject.toml manifests.

Operational Role:
    Resolves [tool.gen_desk.environments.<ENV>] settings from a target gen-desk
    workspace root via gen_desk.core.config.AppConfig.for_environment(), keeping
    configuration ownership centralized in gen-desk without duplicating TOML parsing
    across provisioning and CLI modules. Resolution is strictly read-only and does
    not create directories on disk.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gen_desk.core.config import AppConfig, DatabaseConfig

__version__ = "1.0.0+build.2"

__all__ = [
    "ResolvedEnvironmentConfig",
    "resolve_environment_config",
]


@dataclass(frozen=True)
class ResolvedEnvironmentConfig:
    """Resolved environment configuration bundle anchored to a gen-desk workspace."""

    env_name: str
    root_dir: Path
    pyproject_path: Path
    app_config: AppConfig
    database_config: DatabaseConfig
    db_path: Path
    raw_env: dict[str, Any]


def resolve_environment_config(
    env_name: str = "DEV",
    root_dir: str | Path = ".",
) -> ResolvedEnvironmentConfig:
    """Resolve target environment configuration from gen-desk's pyproject.toml.

    Args:
        env_name: Target environment key ('DEV', 'TEST', 'STAGING', 'PROD').
        root_dir: Target gen-desk workspace directory containing pyproject.toml.

    Returns:
        ResolvedEnvironmentConfig: Normalized paths and validated DatabaseConfig.

    Raises:
        FileNotFoundError: If pyproject.toml does not exist under root_dir.
        KeyError: If target environment is missing from [tool.gen_desk.environments].
    """
    root = Path(root_dir).resolve()
    pyproject_file = root / "pyproject.toml"

    if not pyproject_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {pyproject_file}")

    with open(pyproject_file, "rb") as fh:
        pyproject = tomllib.load(fh)

    env_table = pyproject.get("tool", {}).get("gen_desk", {}).get("environments", {})
    target_key = env_name.strip().upper()

    if target_key not in env_table:
        raise KeyError(f"Environment '{target_key}' not defined under [tool.gen_desk.environments]")

    app_cfg = AppConfig.for_environment(
        target_key,
        root_path=root,
        config_path=pyproject_file,
    )
    raw_db_path = Path(app_cfg.database.db_path)
    db_path = raw_db_path.resolve() if raw_db_path.is_absolute() else (root / raw_db_path).resolve()
    db_config = app_cfg.database.model_copy(update={"db_path": db_path})

    return ResolvedEnvironmentConfig(
        env_name=target_key,
        root_dir=root,
        pyproject_path=pyproject_file,
        app_config=app_cfg,
        database_config=db_config,
        db_path=db_path,
        raw_env=dict(env_table[target_key]),
    )
