"""Path: tests/test_gen_desk_admin/test_entrypoints.py

Contract verification suite for [project.scripts] entrypoints and external decoupling.

Operational Role:
    Verifies pyproject.toml console script registrations, callable target resolution,
    version parity between pyproject.toml and _about.py, and zero legacy in-repo
    system/cli imports across src/gen_desk_admin/.
"""

from __future__ import annotations

import ast
import importlib
import importlib.metadata
import tomllib
from pathlib import Path

import pytest

import gen_desk_admin

__version__ = "1.0.0+build.2"

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_PKG_DIR = REPO_ROOT / "src" / "gen_desk_admin"

EXPECTED_SCRIPTS: dict[str, str] = {
    "gd-init-db": "gen_desk_admin.create_dev_database:main",
    "gd-load-locations": "gen_desk_admin.cli.load_locations:main",
    "gd-load-setup": "gen_desk_admin.cli.load_setup:main",
}


@pytest.mark.smoke
@pytest.mark.integrity
def test_pyproject_scripts_match_canonical_entrypoints() -> None:
    """Verify [project.scripts] declares all canonical gd-* entrypoints."""
    pyproject_file = REPO_ROOT / "pyproject.toml"
    with open(pyproject_file, "rb") as fh:
        data = tomllib.load(fh)

    project_tbl = data.get("project", {})
    assert project_tbl.get("version") == "1.0.0"
    assert gen_desk_admin.__version__.startswith("1.0.0")
    assert project_tbl.get("scripts") == EXPECTED_SCRIPTS


@pytest.mark.unit
@pytest.mark.integrity
def test_declared_console_script_targets_are_callable() -> None:
    """Verify every [project.scripts] target resolves to a callable main function."""
    for target in EXPECTED_SCRIPTS.values():
        mod_path, attr_name = target.split(":", maxsplit=1)
        mod = importlib.import_module(mod_path)
        fn = getattr(mod, attr_name)
        assert callable(fn)

    eps = importlib.metadata.entry_points(group="console_scripts")
    by_name = {ep.name: ep for ep in eps if ep.name in EXPECTED_SCRIPTS}
    for script_name, ep in by_name.items():
        assert ep.value == EXPECTED_SCRIPTS[script_name]
        assert callable(ep.load())


@pytest.mark.unit
@pytest.mark.integrity
def test_no_legacy_in_repo_system_or_cli_imports() -> None:
    """Verify src/gen_desk_admin contains zero legacy system.* or cli.* imports."""
    violations: list[str] = []
    for py_file in sorted(SRC_PKG_DIR.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith(("system", "cli")):
                        violations.append(f"{py_file.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith(("system", "cli")):
                    violations.append(f"{py_file.name}: from {node.module}")

    assert violations == []
