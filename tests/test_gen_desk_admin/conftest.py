"""Path: tests/test_gen_desk_admin/conftest.py

Shared pytest fixtures for gen_desk_admin database provisioning and CLI suites.

Operational Role:
    Provides isolated synthetic gen-desk workspace directories with valid
    [tool.gen_desk.environments.*] manifests for hermetic unit and integration
    testing without touching live workspace files.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

__version__ = "1.0.0+build.1"

__all__ = [
    "gda_workspace_factory",
    "sample_gda_workspace",
]


@pytest.fixture
def gda_workspace_factory(tmp_path: Path) -> Callable[..., Path]:
    """Return a factory provisioning an isolated synthetic gen-desk workspace root."""

    def _build(
        name: str = "gen_desk_workspace",
        env_name: str = "DEV",
        db_rel_path: str = "data/db/gda_dev.db",
        timeout_seconds: float = 15.0,
        extra_env_toml: str = "",
    ) -> Path:
        root = tmp_path / name
        root.mkdir(parents=True, exist_ok=True)
        lines = [
            "[tool.gen_desk]",
            'app_name = "GDA Test Workspace"',
            "",
            f"[tool.gen_desk.environments.{env_name}]",
            f'db_name = "{Path(db_rel_path).name}"',
            f'db_path = "{db_rel_path}"',
            f"timeout_seconds = {timeout_seconds}",
        ]
        if extra_env_toml.strip():
            lines.append(extra_env_toml.strip())
        (root / "pyproject.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return root

    return _build


@pytest.fixture
def sample_gda_workspace(gda_workspace_factory: Callable[..., Path]) -> Path:
    """Provide a default synthetic gen-desk workspace configured for DEV."""
    return gda_workspace_factory()
