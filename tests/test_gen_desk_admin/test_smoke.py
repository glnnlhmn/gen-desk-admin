"""Path: tests/test_gen_desk_admin/test_smoke.py

Bootstrap smoke test verifying gen_desk_admin package metadata.
"""

from __future__ import annotations

import pytest

import gen_desk_admin


@pytest.mark.smoke
@pytest.mark.unit
def test_package_version_is_defined() -> None:
    """Verify gen_desk_admin exposes a non-empty semantic version string."""
    assert isinstance(gen_desk_admin.__version__, str)
    assert gen_desk_admin.__version__.startswith("0.1.0")
