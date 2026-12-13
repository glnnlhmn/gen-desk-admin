"""Path: src/gen_desk_admin/__init__.py

Administrative database provisioning and CLI record-loading utilities for Gen-Desk.
"""

from __future__ import annotations

from gen_desk_admin._about import PACKAGE_NAME, PACKAGE_VERSION
from gen_desk_admin.config import (
    ResolvedEnvironmentConfig,
    resolve_environment_config,
)
from gen_desk_admin.create_dev_database import create_environment_database

__version__ = PACKAGE_VERSION

__all__ = [
    "PACKAGE_NAME",
    "PACKAGE_VERSION",
    "ResolvedEnvironmentConfig",
    "__version__",
    "create_environment_database",
    "resolve_environment_config",
]
